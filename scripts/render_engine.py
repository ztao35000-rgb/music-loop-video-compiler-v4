#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Termux Music Loop Video Compiler V3
-----------------------------------
รวมไฟล์เพลง (.m4a) + วิดีโอสั้นวนลูป (.mp4) + ภาพปก (.png) ตามชื่อ "Name music - By"

V3 = ชุดคำถามครบแบบ V1
   + ระบบฟอนต์ Fallback ของ V2 (แก้ตัวอักษรไทย/สัญลักษณ์ขึ้นเป็นกล่อง)
   + แถบ Progress แบบเปอร์เซ็นต์ใน Terminal ของ V1 (ที่ V2 ทำพัง)
   + คำถามข้อ 3 พิมพ์ skip เพื่อข้ามคำถามที่เหลือได้ (ใช้ค่ามาตรฐานแบบ V2)
"""

import argparse
import colorsys
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    print("[ข้อผิดพลาด] ยังไม่ได้ติดตั้งไลบรารี Pillow")
    print("กรุณารันคำสั่งนี้ใน Termux ก่อนใช้งาน:\n  pkg install python-pillow -y")
    sys.exit(1)


AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".flac", ".aac", ".ogg"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

# คำที่พิมพ์ในคำถามข้อ 3 เพื่อข้ามคำถามที่เหลือ (รวมคำที่เสียงพิมพ์อาจฟังเพี้ยนเป็น script)
SKIP_WORDS = {"skip", "script", "s", "ข้าม"}

# สระบน/ล่าง และวรรณยุกต์ไทย ที่ต้องติดกับพยัญชนะเสมอ
COMBINING_CHARS = {
    0x0E31, 0x0E34, 0x0E35, 0x0E36, 0x0E37, 0x0E38, 0x0E39, 0x0E3A,
    0x0E47, 0x0E48, 0x0E49, 0x0E4A, 0x0E4B, 0x0E4C, 0x0E4D, 0x0E4E,
}


def is_combining(ch: str) -> bool:
    code = ord(ch)
    return (0x0300 <= code <= 0x036F) or (code in COMBINING_CHARS)


# ---------------------------------------------------------------------------
# ระบบฟอนต์ Fallback (จาก V2): เลือกฟอนต์ที่มีตัวอักษรนั้นจริงๆ ทีละตัว
# ---------------------------------------------------------------------------
def discover_font_paths(bold: bool = False, extra_dir: Optional[Path] = None) -> List[str]:
    """ค้นหาฟอนต์ทั้งหมดในเครื่อง Android / Termux และโฟลเดอร์โปรเจกต์ เรียงตามลำดับความสำคัญ"""
    paths: List[str] = []

    # 1. ฟอนต์ที่ผู้ใช้วางไว้เอง (โฟลเดอร์สคริปต์, โฟลเดอร์เพลง และโฟลเดอร์ fonts ในนั้น)
    script_dir = Path(__file__).resolve().parent
    custom_dirs = [script_dir, script_dir / "fonts"]
    if extra_dir:
        custom_dirs.extend([extra_dir, extra_dir / "fonts"])
    for d in custom_dirs:
        if d.exists() and d.is_dir():
            for ext in ("*.ttf", "*.otf", "*.ttc"):
                for p in sorted(d.glob(ext)):
                    paths.append(str(p))

    # 2. ฟอนต์ภาษาไทยของระบบ
    weight_tag = "Bold" if bold else "Regular"
    thai_priority = [
        f"/system/fonts/NotoSansThai-{weight_tag}.ttf",
        f"/system/fonts/NotoSansThaiUI-{weight_tag}.ttf",
        "/system/fonts/NotoSansThai-Bold.ttf",
        "/system/fonts/NotoSansThai-Regular.ttf",
        "/system/fonts/NotoSansThaiUI-Bold.ttf",
        "/system/fonts/NotoSansThaiUI-Regular.ttf",
        "/system/fonts/NotoSansThai[wdth,wght].ttf",
        "/system/fonts/NotoSansThaiUI[wdth,wght].ttf",
        f"/product/fonts/NotoSansThai-{weight_tag}.ttf",
        "/product/fonts/NotoSansThai[wdth,wght].ttf",
    ]
    for p in thai_priority:
        if os.path.exists(p):
            paths.append(p)

    # ฟอนต์ *Thai* อื่นๆ ในเครื่อง (SamsungOneThai, MiSansThai ฯลฯ)
    for sys_dir in ("/system/fonts", "/product/fonts", "/data/data/com.termux/files/usr/share/fonts"):
        if os.path.isdir(sys_dir):
            for root, _, files in os.walk(sys_dir):
                for fn in sorted(files):
                    if "thai" in fn.lower() and fn.lower().endswith((".ttf", ".otf", ".ttc")):
                        paths.append(os.path.join(root, fn))

    # 3. อังกฤษ / ตัวเลข / CJK / Fallback
    termux_dejavu_b = "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
    termux_dejavu = "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans.ttf"
    general_priority = [
        f"/system/fonts/Roboto-{weight_tag}.ttf",
        "/system/fonts/Roboto-Bold.ttf",
        "/system/fonts/Roboto-Regular.ttf",
        "/system/fonts/RobotoStatic-Bold.ttf",
        "/system/fonts/RobotoStatic-Regular.ttf",
        "/system/fonts/Roboto[wdth,wght].ttf",
        "/system/fonts/NotoSansCJK-Regular.ttc",
        "/system/fonts/DroidSansFallback.ttf",
        termux_dejavu_b if bold else termux_dejavu,
        termux_dejavu,
    ]
    for p in general_priority:
        if os.path.exists(p):
            paths.append(p)

    unique_paths: List[str] = []
    seen = set()
    for p in paths:
        if p not in seen:
            seen.add(p)
            unique_paths.append(p)
    return unique_paths


class FontFallbackChain:
    """เลือกฟอนต์อัตโนมัติรายตัวอักษร แก้ปัญหาขึ้นสี่เหลี่ยม (▯▯▯) ในชื่อเพลงภาษาไทย/ผสมหลายภาษา"""

    def __init__(self, font_paths: List[str], size: int, bold: bool = False):
        self.size = size
        self.bold = bold
        self.fonts: List[tuple] = []

        for path in font_paths:
            try:
                f = ImageFont.truetype(path, size)
                # Variable Font (เช่น NotoSansThai[wdth,wght].ttf) ให้ตั้งน้ำหนักตัวหนา
                if bold and "[" in os.path.basename(path):
                    try:
                        f.set_variation_by_name("Bold")
                    except Exception:
                        try:
                            f.set_variation_by_axes([100, 700])
                        except Exception:
                            pass
                nd = f.getmask("\ufffe")
                sig = (nd.size, bytes(nd))
                self.fonts.append((f, sig, path))
            except Exception:
                continue

        if not self.fonts:
            self.fonts.append((ImageFont.load_default(), None, "PIL-Default"))

    @property
    def ascent(self) -> int:
        try:
            return self.fonts[0][0].getmetrics()[0]
        except Exception:
            return self.size

    @staticmethod
    def _supports(entry, ch: str) -> bool:
        f, sig, _ = entry
        if sig is None or ch.isspace():
            return True
        try:
            m = f.getmask(ch)
            return not (m.size == sig[0] and bytes(m) == sig[1])
        except Exception:
            return False

    def pick_font(self, ch: str):
        for entry in self.fonts:
            if self._supports(entry, ch):
                return entry[0]
        return self.fonts[0][0]

    def split_runs(self, text: str) -> List[tuple]:
        """แบ่งข้อความเป็นช่วงตามฟอนต์ที่รองรับ (สระ/วรรณยุกต์ไทยจะอยู่ฟอนต์เดียวกับพยัญชนะเสมอ)"""
        if not text:
            return []
        runs = []
        curr_font = self.pick_font(text[0])
        curr_chars = [text[0]]
        for ch in text[1:]:
            if is_combining(ch):
                curr_chars.append(ch)
                continue
            f = self.pick_font(ch)
            if f is curr_font:
                curr_chars.append(ch)
            else:
                runs.append(("".join(curr_chars), curr_font))
                curr_font = f
                curr_chars = [ch]
        runs.append(("".join(curr_chars), curr_font))
        return runs

    def textlength(self, text: str) -> float:
        return sum(font.getlength(chunk) for chunk, font in self.split_runs(text))

    def draw_baseline(self, draw: ImageDraw.ImageDraw, pos: Tuple[float, float], text: str, fill) -> None:
        """วาดข้อความโดยกำหนดเส้นฐาน (baseline) ทำให้หลายฟอนต์/หลายขนาดเรียงในแนวเดียวกันได้"""
        x, baseline = pos
        for chunk, font in self.split_runs(text):
            draw.text((x, baseline), chunk, font=font, fill=fill, anchor="ls")
            x += font.getlength(chunk)

    def draw_text(self, draw: ImageDraw.ImageDraw, pos: Tuple[float, float], text: str, fill) -> None:
        """วาดข้อความโดยให้ pos เป็นมุมบนซ้ายของข้อความ"""
        self.draw_baseline(draw, (pos[0], pos[1] + self.ascent), text, fill)


def find_clock_font(font_paths: List[str]) -> Optional[str]:
    """เลือกฟอนต์สำหรับตัวเลขเวลาเดินหน้า (drawtext) ต้องเป็นไฟล์ฟอนต์ธรรมดา ไม่ใช่ Variable Font"""
    plain = [p for p in font_paths if "[" not in os.path.basename(p) and p.lower().endswith((".ttf", ".otf"))]
    for p in plain:
        if "roboto" in os.path.basename(p).lower():
            return p
    return plain[0] if plain else None


# ---------------------------------------------------------------------------
# การจับคู่ไฟล์ (จาก V1)
# ---------------------------------------------------------------------------
@dataclass
class SongBundle:
    raw_name: str          # ชื่อเต็ม "Name music - By"
    title: str
    artist: str
    audio_path: Path
    video_path: Path
    cover_path: Path
    relative_dir: Path


def check_dependencies() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        try:
            subprocess.run([tool, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print(f"[ข้อผิดพลาด] ไม่พบโปรแกรม '{tool}' ในระบบ")
            print("กรุณาติดตั้งด้วยคำสั่งใน Termux:\n  pkg update && pkg install ffmpeg -y")
            sys.exit(1)


def check_drawtext_support() -> bool:
    try:
        res = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=True)
        return " drawtext " in res.stdout
    except Exception:
        return False


def parse_music_and_by(raw_name: str) -> Tuple[str, str]:
    """แยก 'Name music - By' (ตัดที่ขีดตัวสุดท้าย เพื่อให้ชื่อเพลงมี ' - ' อยู่ข้างในได้)"""
    cleaned = raw_name.strip()
    if " - " in cleaned:
        title, artist = cleaned.rsplit(" - ", 1)
    elif "-" in cleaned:
        title, artist = cleaned.rsplit("-", 1)
    else:
        return cleaned, "Unknown Artist"

    title = title.strip() or cleaned
    artist = re.sub(r"^by\s+", "", artist.strip(), flags=re.IGNORECASE).strip()
    return title, (artist or "Unknown Artist")


def discover_song_bundles(root_dir: Path, recursive: bool = True) -> List[SongBundle]:
    bundles: List[SongBundle] = []
    seen_audios = set()

    dirs_to_scan: List[Path] = [root_dir]
    if recursive:
        for dirpath, dirnames, _ in os.walk(root_dir):
            dirnames[:] = [d for d in sorted(dirnames) if d.lower() != "output" and not d.startswith(".")]
            for d in dirnames:
                dirs_to_scan.append(Path(dirpath) / d)

    for folder in dirs_to_scan:
        try:
            entries = sorted([p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")])
        except PermissionError:
            print(f"[คำเตือน] ไม่มีสิทธิ์เข้าถึงโฟลเดอร์: {folder}")
            continue

        rel_dir = folder.relative_to(root_dir)

        by_stem: Dict[str, Dict[str, Optional[Path]]] = {}
        for f in entries:
            ext = f.suffix.lower()
            slot = by_stem.setdefault(f.stem, {"audio": None, "video": None, "image": None})
            if ext in AUDIO_EXTS and slot["audio"] is None:
                slot["audio"] = f
            elif ext in VIDEO_EXTS and slot["video"] is None:
                slot["video"] = f
            elif ext in IMAGE_EXTS and slot["image"] is None:
                slot["image"] = f

        # รูปแบบ 1: ไฟล์ชื่อเดียวกันอยู่รวมกัน
        for stem, group in by_stem.items():
            if group["audio"] and group["video"] and group["image"]:
                if group["audio"] in seen_audios:
                    continue
                seen_audios.add(group["audio"])
                title, artist = parse_music_and_by(stem)
                bundles.append(SongBundle(stem, title, artist, group["audio"], group["video"], group["image"], rel_dir))

        # รูปแบบ 2: โฟลเดอร์ย่อยตั้งชื่อ "Name music - By" มีไฟล์อย่างละ 1
        if folder != root_dir and " - " in folder.name:
            audios = [f for f in entries if f.suffix.lower() in AUDIO_EXTS and f not in seen_audios]
            videos = [f for f in entries if f.suffix.lower() in VIDEO_EXTS]
            images = [f for f in entries if f.suffix.lower() in IMAGE_EXTS]
            if len(audios) == 1 and len(videos) == 1 and len(images) == 1:
                seen_audios.add(audios[0])
                title, artist = parse_music_and_by(folder.name)
                bundles.append(SongBundle(folder.name, title, artist, audios[0], videos[0], images[0], rel_dir.parent))

    return bundles


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise ValueError(f"ความยาวไฟล์เสียงไม่ถูกต้อง: {audio_path}")
    return duration


def format_time(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    return f"{total // 60:02d}:{total % 60:02d}"


def extract_accent_color(img: Image.Image) -> Tuple[int, int, int]:
    """สกัดสีเด่นจากภาพปก เพื่อใช้เป็นสีแถบ Progress"""
    small = img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
    best_color = (96, 165, 250)
    best_score = -1.0
    for r, g, b in small.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if s > 0.25 and 0.35 <= v <= 0.98:
            score = (s * 1.6) + (v * 0.8)
            if score > best_score:
                best_score = score
                nr, ng, nb = colorsys.hsv_to_rgb(h, min(1.0, s * 1.1), max(0.78, v))
                best_color = (int(nr * 255), int(ng * 255), int(nb * 255))
    return best_color


def make_rounded_cover(img: Image.Image, size: Tuple[int, int], radius: int) -> Image.Image:
    w, h = size
    src_ratio = img.width / img.height
    dst_ratio = w / h
    if src_ratio > dst_ratio:
        new_w = int(img.height * dst_ratio)
        left = (img.width - new_w) // 2
        cropped = img.crop((left, 0, left + new_w, img.height))
    else:
        new_h = int(img.width / dst_ratio)
        top = (img.height - new_h) // 2
        cropped = img.crop((0, top, img.width, top + new_h))

    resized = cropped.resize((w, h), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, h), radius=radius, fill=255)
    resized.putalpha(mask)
    return resized


def split_clusters(text: str) -> List[str]:
    """แยกพยัญชนะพร้อมสระ/วรรณยุกต์ไม่ให้ขาดจากกันเวลาตัดบรรทัด"""
    clusters: List[str] = []
    for ch in text:
        if clusters and is_combining(ch):
            clusters[-1] += ch
        else:
            clusters.append(ch)
    return clusters


def wrap_text(chain: FontFallbackChain, text: str, max_width: float, max_lines: int = 2) -> List[str]:
    """ตัดบรรทัดอัตโนมัติ รองรับทั้งคำมีเว้นวรรคและข้อความยาวติดกัน (ไทย) พร้อมใส่ ... เมื่อเกินจำนวนบรรทัด"""
    text = text.strip()
    if not text:
        return [""]

    lines: List[str] = []
    current = ""

    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if chain.textlength(candidate) <= max_width:
            current = candidate
            continue

        if current:
            lines.append(current)
            current = ""

        if chain.textlength(word) <= max_width:
            current = word
            continue

        buf = ""
        for cl in split_clusters(word):
            if chain.textlength(buf + cl) <= max_width:
                buf += cl
            else:
                if buf:
                    lines.append(buf)
                buf = cl
        current = buf

    if current:
        lines.append(current)

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        clusters = split_clusters(lines[-1])
        while clusters and chain.textlength("".join(clusters) + "...") > max_width:
            clusters.pop()
        lines[-1] = "".join(clusters).rstrip() + "..."

    return lines or [""]


# ---------------------------------------------------------------------------
# สร้างเลเยอร์กราฟิก (ดีไซน์ของ V1 + ฟอนต์ Fallback ของ V2)
# ---------------------------------------------------------------------------
def build_design_assets(
    cover_path: Path,
    title: str,
    artist: str,
    duration: float,
    width: int,
    height: int,
    has_live_clock: bool,
    tmp_dir: Path,
    fonts: Dict[str, FontFallbackChain],
):
    scale = width / 1920.0

    def s(val: float) -> int:
        return int(round(val * scale))

    raw_cover = Image.open(cover_path).convert("RGB")
    accent_rgb = extract_accent_color(raw_cover)

    # 1. พื้นหลังเบลอจากภาพปก
    bg = raw_cover.resize((width, height), Image.Resampling.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=max(12, s(52))))
    bg = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (width, height), (10, 12, 18, 165)))

    # 2. การ์ดกระจกโปร่งแสง (วาดบนเลเยอร์โปร่งใสแล้วค่อยซ้อน เพื่อให้ความโปร่งใสถูกต้อง)
    margin = s(64)
    card_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(card_layer).rounded_rectangle(
        (margin, margin, width - margin, height - margin),
        radius=s(36),
        fill=(20, 23, 32, 180),
        outline=(255, 255, 255, 42),
        width=max(1, s(2)),
    )
    bg = Image.alpha_composite(bg, card_layer)

    # 3. รูปปก + เงา + เส้นขอบบางๆ
    cov_x, cov_y = s(124), s(124)
    cov_size = s(360)
    cov_radius = s(28)
    rounded_cover = make_rounded_cover(raw_cover, (cov_size, cov_size), radius=cov_radius)

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (cov_x, cov_y + s(14), cov_x + cov_size, cov_y + cov_size + s(14)),
        radius=cov_radius,
        fill=(0, 0, 0, 135),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(6, s(22))))
    bg = Image.alpha_composite(bg, shadow)
    bg.paste(rounded_cover, (cov_x, cov_y), rounded_cover)

    edge_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(edge_layer).rounded_rectangle(
        (cov_x, cov_y, cov_x + cov_size, cov_y + cov_size),
        radius=cov_radius,
        outline=(255, 255, 255, 55),
        width=max(1, s(2)),
    )
    bg = Image.alpha_composite(bg, edge_layer)

    # 4. ข้อความ (ใช้สีทึบ เพราะพื้นหลังเป็นภาพทึบแล้ว)
    draw = ImageDraw.Draw(bg)
    text_x = cov_x + cov_size + s(44)
    vid_x, vid_y, vid_w, vid_h = s(1210), s(124), s(586), s(832)
    max_text_w = (vid_x - s(44)) - text_x

    title_font = fonts["title"] if len(title) <= 28 else fonts["title_small"]
    title_lines = wrap_text(title_font, title, max_text_w, max_lines=3)
    line_step = int(title_font.size * 1.26)
    curr_y = cov_y + s(28)
    for line in title_lines:
        title_font.draw_text(draw, (text_x, curr_y), line, fill=(255, 255, 255))
        curr_y += line_step

    curr_y += s(14)
    draw.rounded_rectangle(
        (text_x, curr_y, text_x + s(56), curr_y + s(5)),
        radius=s(3),
        fill=accent_rgb,
    )

    # "By <ศิลปิน>" จัดให้อยู่บนเส้นฐานเดียวกัน
    curr_y += s(22)
    by_font = fonts["by_label"]
    artist_font = fonts["artist"]
    prefix_w = by_font.textlength("By ")
    artist_lines = wrap_text(artist_font, artist, max_text_w - prefix_w, max_lines=2)
    baseline = curr_y + artist_font.ascent
    by_font.draw_baseline(draw, (text_x, baseline), "By ", fill=(175, 185, 202))
    for idx, aline in enumerate(artist_lines):
        ax = text_x + prefix_w if idx == 0 else text_x
        artist_font.draw_baseline(draw, (ax, baseline), aline, fill=(235, 240, 248))
        baseline += int(artist_font.size * 1.25)

    # 5. เวลา + รางแถบ Progress
    bar_x = cov_x
    bar_w = (vid_x - s(52)) - bar_x
    bar_h = max(8, s(14))
    bar_y = vid_y + vid_h - s(36)
    bar_radius = bar_h // 2

    time_font = fonts["time"]
    time_y = bar_y - s(44)
    dur_str = format_time(duration)
    dur_w = time_font.textlength(dur_str)
    time_font.draw_text(draw, (bar_x + bar_w - dur_w, time_y), dur_str, fill=(195, 205, 220))
    if not has_live_clock:
        time_font.draw_text(draw, (bar_x, time_y), "00:00", fill=(195, 205, 220))

    # รางแถบโปร่งแสง: ซ้อนผ่านเลเยอร์ (วาดตรงๆ ลงภาพ RGBA แล้วแปลงเป็น RGB จะกลายเป็นสีขาวทึบ)
    track_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(track_layer).rounded_rectangle(
        (bar_x, bar_y, bar_x + bar_w, bar_y + bar_h),
        radius=bar_radius,
        fill=(255, 255, 255, 48),
    )
    bg = Image.alpha_composite(bg, track_layer)

    bg_path = tmp_dir / "bg.png"
    bg.convert("RGB").save(bg_path)

    # 6. แถบเติมสี ไล่เฉดจากสีเด่นของปกไปขาว ปลายแถบมน + จุดสว่างที่หัวแถบ
    bar_fill = Image.new("RGBA", (bar_w, bar_h), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(bar_fill)
    for x in range(bar_w):
        ratio = x / max(1, bar_w - 1)
        col = tuple(int(c + (255 - c) * ratio * 0.65) for c in accent_rgb)
        fdraw.line([(x, 0), (x, bar_h)], fill=col + (255,))
    fdraw.ellipse((bar_w - bar_h + 1, 1, bar_w - 1, bar_h - 1), fill=(255, 255, 255, 255))
    pill = Image.new("L", (bar_w, bar_h), 0)
    ImageDraw.Draw(pill).rounded_rectangle((0, 0, bar_w - 1, bar_h - 1), radius=bar_radius, fill=255)
    bar_fill.putalpha(pill)
    bar_path = tmp_dir / "bar_fill.png"
    bar_fill.save(bar_path)

    # 7. หน้ากากชั้นบน: เจาะรูตามรางแถบ (แถบเลื่อนเข้ามาจากซ้ายและถูกตัดขอบมนพอดี) + กรอบวิดีโอขวา
    fg_mask = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    pad = s(12)
    bx0, by0 = max(0, bar_x - bar_w - pad), max(0, bar_y - pad)
    bx1, by1 = min(width, bar_x + bar_w + pad), min(height, bar_y + bar_h + pad)
    bar_patch = bg.crop((bx0, by0, bx1, by1)).convert("RGBA")
    bar_hole = Image.new("L", (bx1 - bx0, by1 - by0), 255)
    ImageDraw.Draw(bar_hole).rounded_rectangle(
        (bar_x - bx0, bar_y - by0, bar_x - bx0 + bar_w, bar_y - by0 + bar_h),
        radius=bar_radius,
        fill=0,
    )
    bar_patch.putalpha(bar_hole)
    fg_mask.paste(bar_patch, (bx0, by0), bar_patch)

    vid_radius = s(28)
    border_pad = max(3, s(5))
    vid_patch = bg.crop((vid_x, vid_y, vid_x + vid_w, vid_y + vid_h)).convert("RGBA")
    vid_hole = Image.new("L", (vid_w, vid_h), 255)
    ImageDraw.Draw(vid_hole).rounded_rectangle(
        (border_pad, border_pad, vid_w - border_pad, vid_h - border_pad),
        radius=vid_radius,
        fill=0,
    )
    vid_patch.putalpha(vid_hole)
    fg_mask.paste(vid_patch, (vid_x, vid_y), vid_patch)

    ImageDraw.Draw(fg_mask).rounded_rectangle(
        (border_pad + vid_x, border_pad + vid_y, vid_x + vid_w - border_pad, vid_y + vid_h - border_pad),
        radius=vid_radius,
        outline=(255, 255, 255, 165),
        width=max(2, s(3)),
    )

    fg_path = tmp_dir / "fg_mask.png"
    fg_mask.save(fg_path)

    inner_video_box = (
        vid_x + border_pad,
        vid_y + border_pad,
        vid_w - border_pad * 2,
        vid_h - border_pad * 2,
    )
    clock_pos = (bar_x, time_y, s(26))
    return bg_path, bar_path, fg_path, (bar_x, bar_y, bar_w, bar_h), inner_video_box, clock_pos


# ---------------------------------------------------------------------------
# เรนเดอร์ + แถบ Progress ใน Terminal (จาก V1)
# ---------------------------------------------------------------------------
def _parse_progress_seconds(line: str) -> Optional[float]:
    """อ่านเวลาที่เรนเดอร์ไปแล้วจากบรรทัด -progress ของ FFmpeg (รองรับหลายรุ่น)"""
    try:
        if line.startswith(("out_time_us=", "out_time_ms=")):
            value = line.split("=", 1)[1]
            if value.lstrip("-").isdigit():
                return max(0.0, int(value) / 1_000_000.0)
        elif line.startswith("out_time="):
            value = line.split("=", 1)[1]
            if value and value[0] != "N":
                hh, mm, ss = value.split(":")
                return max(0.0, int(hh) * 3600 + int(mm) * 60 + float(ss))
    except (ValueError, IndexError):
        pass
    return None


def run_ffmpeg_with_progress(cmd: List[str], total_duration: float) -> None:
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        universal_newlines=True,
    )

    recent_logs: List[str] = []
    assert process.stdout is not None

    def show(current_sec: float) -> None:
        pct = min(100.0, (current_sec / total_duration) * 100.0) if total_duration > 0 else 0.0
        bar_len = 24
        filled = int(bar_len * pct / 100.0)
        bar_vis = "█" * filled + "░" * (bar_len - filled)
        sys.stdout.write(
            f"\r    ความคืบหน้า: [{bar_vis}] {pct:5.1f}% "
            f"({format_time(current_sec)} / {format_time(total_duration)})"
        )
        sys.stdout.flush()

    try:
        for line in process.stdout:
            clean = line.strip()
            if not clean:
                continue
            sec = _parse_progress_seconds(clean)
            if sec is not None:
                show(sec)
                continue
            if not re.match(r"^[a-z_0-9:\[\]]+=\S*$", clean):
                # บรรทัดที่ไม่ใช่ค่า progress (เช่น ข้อความ error) เก็บไว้แสดงเมื่อเรนเดอร์ล้มเหลว
                recent_logs.append(clean)
                if len(recent_logs) > 25:
                    recent_logs.pop(0)
        return_code = process.wait()
    except BaseException:
        process.kill()
        process.wait()
        sys.stdout.write("\n")
        raise

    if return_code == 0:
        show(total_duration)
    sys.stdout.write("\n")
    sys.stdout.flush()

    if return_code != 0:
        raise RuntimeError(f"FFmpeg ทำงานล้มเหลว (Exit Code {return_code}):\n" + "\n".join(recent_logs))


def compile_single_bundle(
    bundle: SongBundle,
    output_root: Path,
    width: int,
    height: int,
    fps: int,
    preset: str,
    crf: int,
    overwrite: bool,
    clock_font: Optional[str],
    fonts: Dict[str, FontFallbackChain],
) -> str:
    target_dir = output_root / bundle.relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_file = target_dir / f"{bundle.raw_name}.mp4"

    if out_file.exists() and not overwrite:
        print(f"  [ข้าม] พบไฟล์ที่เรนเดอร์ไว้แล้ว: {out_file.name}")
        return "skipped"

    duration = get_audio_duration(bundle.audio_path)
    print(f"  เพลง   : {bundle.title}")
    print(f"  ศิลปิน  : By {bundle.artist}")
    print(f"  ความยาว: {format_time(duration)} ({duration:.2f} วินาที)")

    has_live_clock = clock_font is not None

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        bg_path, bar_path, fg_path, (bx, by, bw, _), (vx, vy, vw, vh), (cx, cy, csize) = build_design_assets(
            cover_path=bundle.cover_path,
            title=bundle.title,
            artist=bundle.artist,
            duration=duration,
            width=width,
            height=height,
            has_live_clock=has_live_clock,
            tmp_dir=tmp_dir,
            fonts=fonts,
        )

        filters = [
            f"[1:v]scale={vw}:{vh}:force_original_aspect_ratio=increase,crop={vw}:{vh},fps={fps},setsar=1[loopvid]",
            f"[0:v][loopvid]overlay={vx}:{vy}:shortest=0[v1]",
            f"[v1][2:v]overlay=x='{bx}-{bw}*(1-min(t/{duration:.4f},1))':y={by}[v2]",
        ]

        if has_live_clock:
            escaped_font = clock_font.replace(":", r"\:")
            filters.append("[v2][3:v]overlay=0:0[v3]")
            filters.append(
                f"[v3]drawtext=fontfile='{escaped_font}':"
                f"text='%{{pts\\:gmtime\\:0\\:%M\\\\\\:%S}}':"
                f"x={cx}:y={cy}:fontsize={csize}:fontcolor=0xCBD5E1[outv]"
            )
        else:
            filters.append("[v2][3:v]overlay=0:0[outv]")

        filter_complex = ";".join(filters)

        temp_out = target_dir / f".rendering_{bundle.raw_name}.mp4"
        if temp_out.exists():
            temp_out.unlink()

        fr = str(fps)
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-loglevel", "error",
            "-progress", "pipe:1", "-nostats",
            "-framerate", fr, "-loop", "1", "-i", str(bg_path),
            "-stream_loop", "-1", "-i", str(bundle.video_path),
            "-framerate", fr, "-loop", "1", "-i", str(bar_path),
            "-framerate", fr, "-loop", "1", "-i", str(fg_path),
            "-i", str(bundle.audio_path),
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "4:a",
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            "-t", f"{duration:.4f}",
            str(temp_out),
        ]

        try:
            run_ffmpeg_with_progress(cmd, duration)
            temp_out.replace(out_file)
            print(f"  [สำเร็จ] บันทึกที่ -> {out_file}")
            return "rendered"
        except BaseException:
            if temp_out.exists():
                temp_out.unlink()
            raise


# ---------------------------------------------------------------------------
# คำถามโต้ตอบ (แบบ V1) + พิมพ์ skip ที่ข้อ 3 เพื่อข้ามที่เหลือ (แบบ V2)
# ---------------------------------------------------------------------------
def interactive_prompt(args: argparse.Namespace) -> argparse.Namespace:
    print("=" * 56)
    print("  ระบบรวมไฟล์เพลง + วิดีโอวนลูป + ภาพปก (Termux Compiler V3)")
    print("  รูปแบบชื่อ: Name music - By")
    print("=" * 56)

    if not args.input:
        default_dir = "/sdcard/MusicRender"
        user_dir = input(f"\n1. ระบุตำแหน่งโฟลเดอร์ที่เก็บไฟล์ [ค่าเริ่มต้น: {default_dir}]: ").strip().strip('"').strip("'")
        args.input = user_dir if user_dir else default_dir

    if args.recursive is None:
        rec_ans = input("2. ให้สแกนดูทุกโฟลเดอร์ย่อยทั้งหมดด้วยหรือไม่? (y/n) [ค่าเริ่มต้น: y]: ").strip().lower()
        args.recursive = (rec_ans != "n")

    if not args.quality:
        q_ans = input(
            "3. เลือกความละเอียดวิดีโอ (1080p / 720p) หรือพิมพ์ skip เพื่อข้ามคำถามที่เหลือ [ค่าเริ่มต้น: 1080p]: "
        ).strip().lower()
        if q_ans in SKIP_WORDS:
            args.quality = "720p"
            print("   -> ข้ามคำถามที่เหลือ ใช้ค่ามาตรฐาน: 720p และไม่เขียนทับไฟล์เดิม")
            print("-" * 56)
            return args
        args.quality = "720p" if q_ans == "720p" else "1080p"

    if not args.force:
        ow_ans = input("4. หากมีไฟล์ที่เรนเดอร์ไว้แล้ว ให้เขียนทับใหม่หรือไม่? (y/n) [ค่าเริ่มต้น: n]: ").strip().lower()
        args.force = (ow_ans == "y")

    print("-" * 56)
    return args


def main() -> None:
    parser = argparse.ArgumentParser(
        description="รวมชุดไฟล์ .m4a + .mp4 (loop) + .png ตามรูปแบบชื่อ 'Name music - By'"
    )
    parser.add_argument("-i", "--input", type=str, default=None, help="ตำแหน่งโฟลเดอร์หลักที่เก็บไฟล์")
    parser.add_argument("-o", "--output", type=str, default=None, help="โฟลเดอร์ปลายทาง (ค่าเริ่มต้น: <โฟลเดอร์หลัก>/output)")
    parser.add_argument("-r", "--recursive", action=argparse.BooleanOptionalAction, default=None,
                        help="สแกนทุกโฟลเดอร์ย่อย (--recursive / --no-recursive)")
    parser.add_argument("-q", "--quality", choices=["720p", "1080p"], default=None, help="ความละเอียดวิดีโอ")
    parser.add_argument("-f", "--force", action="store_true", help="เขียนทับไฟล์ที่เรนเดอร์เสร็จแล้ว")
    parser.add_argument("--preset", type=str, default="veryfast", help="ความเร็วเข้ารหัส FFmpeg (ultrafast, veryfast, medium ...)")
    args = parser.parse_args()

    if not args.input:
        args = interactive_prompt(args)
    else:
        args.input = args.input.strip().strip('"').strip("'")
        if args.recursive is None:
            args.recursive = True
        if not args.quality:
            args.quality = "1080p"

    check_dependencies()

    root_dir = Path(args.input).expanduser().resolve()
    if not root_dir.exists() or not root_dir.is_dir():
        print(f"\n[ข้อผิดพลาด] ไม่พบโฟลเดอร์: {root_dir}")
        print("คำแนะนำ: ตรวจสอบชื่อโฟลเดอร์ หรือรัน 'termux-setup-storage' หากเข้าถึง /sdcard ไม่ได้")
        sys.exit(1)

    output_root = Path(args.output).expanduser().resolve() if args.output else (root_dir / "output")
    width, height = (1920, 1080) if args.quality == "1080p" else (1280, 720)
    crf = 19 if args.quality == "1080p" else 20
    fps = 30
    scale = width / 1920.0

    def S(v: float) -> int:
        return int(round(v * scale))

    # โหลดฟอนต์พร้อมระบบ Fallback
    bold_paths = discover_font_paths(bold=True, extra_dir=root_dir)
    reg_paths = discover_font_paths(bold=False, extra_dir=root_dir)
    fonts = {
        "title": FontFallbackChain(bold_paths, S(50), bold=True),
        "title_small": FontFallbackChain(bold_paths, S(42), bold=True),
        "by_label": FontFallbackChain(reg_paths, S(30)),
        "artist": FontFallbackChain(bold_paths, S(32), bold=True),
        "time": FontFallbackChain(reg_paths, S(26)),
    }
    loaded = [os.path.basename(p) for _, _, p in fonts["title"].fonts[:3]]

    clock_font = find_clock_font(reg_paths) if check_drawtext_support() else None

    print(f"\nโฟลเดอร์ต้นทาง : {root_dir}")
    print(f"โฟลเดอร์ปลายทาง: {output_root}")
    print(f"สแกนโฟลเดอร์ย่อย: {'เปิดใช้งาน (ดูทั้งหมด)' if args.recursive else 'ปิด (เฉพาะโฟลเดอร์นี้)'}")
    print(f"ความละเอียด    : {width}x{height} @ {fps}fps (preset={args.preset})")
    print(f"ฟอนต์ที่โหลด   : {', '.join(loaded)}\n")

    bundles = discover_song_bundles(root_dir, recursive=args.recursive)
    if not bundles:
        print("[ไม่พบชุดไฟล์ที่ครบคู่]")
        print("กรุณาตรวจสอบว่าในโฟลเดอร์มีไฟล์ครบทั้ง 3 ชนิดและชื่อตรงกัน เช่น:")
        print("  • Dark Jingley Mystery Hole - Duckable.m4a")
        print("  • Dark Jingley Mystery Hole - Duckable.mp4")
        print("  • Dark Jingley Mystery Hole - Duckable.png")
        sys.exit(0)

    print(f"พบชุดเพลงที่พร้อมประมวลผลทั้งหมด {len(bundles)} รายการ:\n")

    stats = {"rendered": 0, "skipped": 0, "failed": 0}

    try:
        for idx, bundle in enumerate(bundles, start=1):
            print(f"[{idx}/{len(bundles)}] กำลังตรวจสอบ: {bundle.raw_name}")
            try:
                status = compile_single_bundle(
                    bundle=bundle,
                    output_root=output_root,
                    width=width,
                    height=height,
                    fps=fps,
                    preset=args.preset,
                    crf=crf,
                    overwrite=args.force,
                    clock_font=clock_font,
                    fonts=fonts,
                )
                stats[status] += 1
            except Exception as err:
                stats["failed"] += 1
                print(f"  [ล้มเหลว] เกิดข้อผิดพลาดกับ '{bundle.raw_name}':\n  {err}")
            print()
    except KeyboardInterrupt:
        print("\n[หยุดการทำงานโดยผู้ใช้]")

    print("=" * 56)
    print(f"สรุปผลการทำงาน: สำเร็จ {stats['rendered']} | ข้าม {stats['skipped']} | ล้มเหลว {stats['failed']}")
    print(f"ไฟล์วิดีโอทั้งหมดถูกจัดเก็บไว้ที่: {output_root}")
    print("=" * 56)


if __name__ == "__main__":
    main()
