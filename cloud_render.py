#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitHub Actions client. Media and results are encrypted for public repositories."""

import base64
import ctypes
import ctypes.util
import getpass
import json
import re
import secrets
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

from scripts.secure_bundle import encrypt_bytes, decrypt_bytes

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = Path.home() / ".config" / "music-loop-video-compiler-v4"
CONFIG_FILE = CONFIG_DIR / "config.json"
API = "https://api.github.com"
SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "Music-Loop-Video-Compiler-V4",
})


def api_headers(token):
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


def save_config(data):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        CONFIG_FILE.chmod(0o600)
        CONFIG_DIR.chmod(0o700)
    except OSError:
        pass


def reset_key():
    if CONFIG_FILE.exists():
        CONFIG_FILE.unlink()
        print("ลบ GitHub Key และค่าการเชื่อมต่อที่บันทึกในเครื่องแล้ว")
    else:
        print("ไม่พบ GitHub Key ที่บันทึกไว้")
    print("การ Reset ไม่ได้เพิกถอน Token ใน GitHub; หากต้องการเพิกถอน ให้ลบ Token ใน GitHub Settings")


def load_config():
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if data.get("token") and data.get("repo"):
                return data
        except Exception:
            pass
    print("\n--- GitHub Fork Setup ---")
    print("ขั้นแรกต้อง Fork โปรเจกต์ต้นฉบับเข้าบัญชี GitHub ของคุณก่อน")
    print("ต้นฉบับ: ztao35000-rgb/music-loop-video-compiler-v4")
    print("จากนั้นใส่ชื่อ Fork ของคุณ เช่น yourname/music-loop-video-compiler-v4")
    repo = input("GitHub Fork Repository (owner/repository): ").strip().strip("/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("รูปแบบ Repository ไม่ถูกต้อง")
    print("\nวาง Fine-grained Personal Access Token ที่จำกัดสิทธิ์เฉพาะ Repository นี้")
    print("สิทธิ์ที่ต้องใช้: Contents (Read and write), Actions (Read and write), Secrets (Read and write)")
    token = getpass.getpass("GitHub Key (ไม่แสดงบนหน้าจอ): ").strip()
    if not token:
        raise ValueError("ไม่ได้ใส่ GitHub Token")
    save_config({"repo": repo, "token": token})
    return {"repo": repo, "token": token}


def request(method, url, token, **kwargs):
    response = SESSION.request(method, url, headers=api_headers(token), timeout=60, **kwargs)
    if not response.ok:
        try:
            detail = response.json().get("message", response.text[:500])
        except Exception:
            detail = response.text[:500]
        raise RuntimeError(f"GitHub API {response.status_code}: {detail}")
    return response


def validate_access(repo, token):
    data = request("GET", f"{API}/repos/{repo}", token).json()
    upstream = "ztao35000-rgb/music-loop-video-compiler-v4"
    # เจ้าของโปรเจกต์ต้นฉบับใช้ repo ตัวเองได้เลย; คนอื่นต้องใช้ Fork ที่มาจากต้นฉบับ
    if (data.get("full_name") or repo).lower() != upstream:
        if not data.get("fork"):
            raise RuntimeError("Repository นี้ไม่ใช่ Fork. กรุณากด Fork จาก ztao35000-rgb/music-loop-video-compiler-v4 ไปยังบัญชีของคุณก่อน")
        parent = (data.get("parent") or {}).get("full_name", "").lower()
        if parent != upstream:
            raise RuntimeError("Fork นี้ไม่ได้มาจากโปรเจกต์ต้นฉบับ ztao35000-rgb/music-loop-video-compiler-v4")
    branch = data.get("default_branch") or "main"
    workflow = request("GET", f"{API}/repos/{repo}/actions/workflows/render.yml", token).json()
    if workflow.get("state") != "active":
        raise RuntimeError("GitHub Actions ของ Fork ยังไม่เปิดใช้งาน: เข้า Repository > Actions แล้วกด Enable Actions ก่อน")
    request("GET", f"{API}/repos/{repo}/actions/secrets/public-key", token)
    return branch


def connect_and_validate():
    """Validate saved GitHub credentials and let the user edit/retry/cancel."""
    cfg = load_config()
    repo, token = cfg["repo"], cfg["token"]
    while True:
        print(f"\\nกำลังตรวจสอบ GitHub Key และ Repository: {repo}")
        try:
            branch = validate_access(repo, token)
            return repo, token, branch
        except Exception as exc:
            message = str(exc)
            is_auth = "401" in message or "Bad credentials" in message
            is_permission = "403" in message or "Resource not accessible" in message
            print(f"\\n[เชื่อมต่อไม่สำเร็จ] {message}")
            if is_auth:
                print("Token นี้ไม่ถูกต้อง หมดอายุ หรือถูกเพิกถอน")
            elif is_permission:
                print("Token ใช้งานได้บางส่วน แต่สิทธิ์ Repository/Actions/Secrets ยังไม่ครบ")
            else:
                print("ตรวจสอบอินเทอร์เน็ต ชื่อ Repository และการตั้งค่า GitHub")
            print("\nเลือกการดำเนินการ:")
            print("  [1] Edit GitHub Key (ใส่ Token ใหม่)")
            print("  [2] Retry (ตรวจสอบอีกครั้ง)")
            print("  [3] Change Fork Repository (เปลี่ยนไปใช้ Fork ของคุณ)")
            print("  [4] Edit both (เปลี่ยนทั้ง Repository และ Token)")
            print("  [0] Cancel (กลับออกโดยไม่ลบค่าที่บันทึก)")
            choice = input("เลือก [ค่าเริ่มต้น: 1]: ").strip() or "1"
            if choice in ("1", "4"):
                new_token = getpass.getpass("GitHub Key ใหม่ (ไม่แสดงบนหน้าจอ): ").strip()
                if not new_token:
                    print("ไม่ได้ใส่ Token — ยังเก็บค่าเดิมไว้")
                    continue
                token = new_token
            if choice in ("3", "4"):
                new_repo = input("GitHub Fork Repository ใหม่ (owner/music-loop-video-compiler-v4): ").strip().strip("/")
                if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", new_repo):
                    print("รูปแบบ Repository ไม่ถูกต้อง — ยังเก็บค่าเดิมไว้")
                    continue
                repo = new_repo
            if choice in ("1", "3", "4"):
                save_config({"repo": repo, "token": token})
                print("บันทึกการตั้งค่าแล้ว กำลังตรวจสอบ...")
            elif choice == "2":
                continue
            else:
                raise KeyboardInterrupt


def make_input_zip(source_dir):
    source = Path(source_dir).expanduser().resolve()
    if not source.is_dir():
        raise FileNotFoundError(f"ไม่พบโฟลเดอร์ต้นทาง: {source}")
    archive = ROOT / "music-loop-input.zip"
    count = 0
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zf:
        for path in source.rglob("*"):
            if not path.is_file() or any(part.startswith(".") for part in path.relative_to(source).parts):
                continue
            if path.suffix.lower() not in {".m4a", ".mp3", ".wav", ".flac", ".aac", ".ogg",
                                           ".mp4", ".mov", ".mkv", ".webm",
                                           ".png", ".jpg", ".jpeg", ".webp"}:
                continue
            zf.write(path, path.relative_to(source).as_posix())
            count += 1
    if count == 0:
        archive.unlink(missing_ok=True)
        raise RuntimeError("ไม่พบไฟล์เพลง วิดีโอ หรือภาพปกในโฟลเดอร์")
    return archive, count


def libsodium_seal(public_key_b64, message):
    libname = ctypes.util.find_library("sodium") or "libsodium.so"
    sodium = ctypes.CDLL(libname)
    sodium.sodium_init()
    public_key = base64.b64decode(public_key_b64)
    if len(public_key) != 32:
        raise ValueError("GitHub returned an invalid libsodium public key")
    output = ctypes.create_string_buffer(len(message) + 48)
    message_buffer = ctypes.create_string_buffer(message, len(message))
    public_key_buffer = ctypes.create_string_buffer(public_key, len(public_key))
    sodium.crypto_box_seal.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_void_p
    ]
    sodium.crypto_box_seal.restype = ctypes.c_int
    result = sodium.crypto_box_seal(output, message_buffer, len(message), public_key_buffer)
    if result != 0:
        raise RuntimeError("libsodium crypto_box_seal failed")
    return base64.b64encode(output.raw[:len(message) + 48]).decode("ascii")


def set_repo_secret(repo, token, name, value):
    pub = request("GET", f"{API}/repos/{repo}/actions/secrets/public-key", token).json()
    encrypted = libsodium_seal(pub["key"], value.encode("utf-8"))
    request("PUT", f"{API}/repos/{repo}/actions/secrets/{name}", token,
            json={"encrypted_value": encrypted, "key_id": pub["key_id"]})


def preflight_secret_write(repo, token):
    """Verify Secrets: write before preparing or uploading the user's media."""
    pub = request("GET", f"{API}/repos/{repo}/actions/secrets/public-key", token).json()
    name = "V4_PERMISSION_CHECK_" + secrets.token_hex(6).upper()
    encrypted = libsodium_seal(pub["key"], b"music-loop-v4-permission-check")
    request("PUT", f"{API}/repos/{repo}/actions/secrets/{name}", token,
            json={"encrypted_value": encrypted, "key_id": pub["key_id"]})
    delete_repo_secret(repo, token, name)
    print("ตรวจสอบผ่าน: Secrets Read and write")


def delete_repo_secret(repo, token, name):
    response = SESSION.delete(f"{API}/repos/{repo}/actions/secrets/{name}",
                              headers=api_headers(token), timeout=30)
    if response.status_code not in (204, 404):
        raise RuntimeError(f"ลบ GitHub Secret ไม่สำเร็จ: HTTP {response.status_code}")


def create_release(repo, token, tag):
    return request("POST", f"{API}/repos/{repo}/releases", token, json={
        "tag_name": tag,
        "name": f"Encrypted Cloud Render Input {tag}",
        "body": "Encrypted temporary input bundle. Decryption key is delivered separately as a repository secret.",
        "draft": False,
        "prerelease": True,
    }).json()


def upload_release_asset(release, archive, token):
    """Upload encrypted bundle with retries for unstable mobile connections."""
    upload_url = release["upload_url"].split("{", 1)[0] + "?name=music-loop-input.zip.enc"
    headers = api_headers(token)
    headers["Content-Type"] = "application/octet-stream"
    headers["Content-Length"] = str(archive.stat().st_size)
    size_mb = archive.stat().st_size / (1024 * 1024)
    last_error = None
    def uploaded_asset_exists():
        try:
            assets = request("GET", release["assets_url"], token).json()
            return any(a.get("name") == "music-loop-input.zip.enc"
                       and a.get("size") == archive.stat().st_size
                       for a in assets)
        except Exception:
            return False
    for attempt in range(1, 5):
        try:
            print(f"อัปโหลดไฟล์เข้ารหัส {size_mb:.1f} MB (ครั้งที่ {attempt}/4)...")
            with archive.open("rb") as f:
                response = requests.post(upload_url, headers=headers, data=f, timeout=(30, 900))
            if response.ok:
                print("อัปโหลดไฟล์สำเร็จ")
                return
            if response.status_code == 422 and uploaded_asset_exists():
                print("ตรวจพบไฟล์ที่อัปโหลดสำเร็จแล้ว แม้การตอบกลับครั้งก่อนขาดหาย")
                return
            detail = response.text[:400]
            if response.status_code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError(f"อัปโหลดไฟล์เข้ารหัสไม่สำเร็จ ({response.status_code}): {detail}")
            last_error = RuntimeError(f"HTTP {response.status_code}: {detail}")
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc
            if uploaded_asset_exists():
                print("ตรวจพบไฟล์บน GitHub แล้ว แม้การตอบกลับการอัปโหลดขาดหาย")
                return
        if attempt < 4:
            wait = min(8 * attempt, 30)
            print(f"การเชื่อมต่อขาดระหว่างส่งไฟล์ จะเริ่มส่งใหม่ทั้งไฟล์ใน {wait} วินาที...")
            time.sleep(wait)
    raise RuntimeError(f"อัปโหลดไฟล์ไม่สำเร็จหลังลอง 4 ครั้ง: {last_error}. ไฟล์ต้นฉบับในมือถือยังไม่ถูกลบ กรุณาตรวจอินเทอร์เน็ตแล้วลองใหม่")


def dispatch(repo, token, tag, secret_name, quality, preset, branch):
    request("POST", f"{API}/repos/{repo}/actions/workflows/render.yml/dispatches", token,
            json={"ref": branch, "inputs": {
                "release_tag": tag, "secret_name": secret_name,
                "quality": quality, "preset": preset,
            }})


def wait_for_run(repo, token, started_at):
    url = f"{API}/repos/{repo}/actions/workflows/render.yml/runs"
    print("\nกำลังรอ GitHub Actions เริ่มทำงาน...")
    run = None
    start_dt = datetime.fromisoformat(started_at.replace("Z", "+00:00")) if isinstance(started_at, str) else started_at
    for _ in range(60):
        payload = request("GET", url, token, params={"event": "workflow_dispatch", "per_page": 20}).json()
        for candidate in payload.get("workflow_runs", []):
            created = candidate.get("created_at")
            if created and datetime.fromisoformat(created.replace("Z", "+00:00")) >= start_dt:
                run = candidate
                break
        if run:
            break
        time.sleep(5)
    if not run:
        raise TimeoutError("ไม่พบ Workflow Run ภายในเวลาที่กำหนด")
    run_id = run["id"]
    print(f"Workflow Run: {run.get('html_url')}")
    while True:
        run = request("GET", f"{API}/repos/{repo}/actions/runs/{run_id}", token).json()
        status, conclusion = run.get("status"), run.get("conclusion")
        print(f"สถานะ: {status}" + (f" / {conclusion}" if conclusion else ""), end="\r", flush=True)
        if status == "completed":
            print()
            return run_id, conclusion, run.get("html_url")
        time.sleep(12)


def _safe_extract_rendered_zip(payload: bytes, destination: Path) -> list[Path]:
    """Extract rendered files without allowing zip-slip paths or symlink entries."""
    import io
    import shutil
    import stat

    destination.mkdir(parents=True, exist_ok=True)
    extracted = []
    root = destination.resolve()
    try:
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                member = Path(info.filename)
                if member.is_absolute() or not member.parts or any(part in ("", ".", "..") for part in member.parts):
                    raise RuntimeError(f"พบ path ที่ไม่ปลอดภัยในไฟล์ผลลัพธ์: {info.filename}")
                mode = (info.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode):
                    raise RuntimeError(f"ไม่อนุญาต symlink ในไฟล์ผลลัพธ์: {info.filename}")
                target = (root / member).resolve()
                if target != root and root not in target.parents:
                    raise RuntimeError(f"พบ path ที่ออกนอกโฟลเดอร์ผลลัพธ์: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                if target.suffix.lower() == ".mp4" and target.stat().st_size > 0:
                    extracted.append(target)
        if not extracted:
            raise RuntimeError("ถอดรหัสแล้วแต่ไม่พบไฟล์ MP4 ที่สมบูรณ์ใน Artifact")
        return extracted
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def download_and_decrypt_artifact(repo, token, run_id, key_hex):
    """Download the Actions artifact, decrypt it, and return MP4 files to this device."""
    data = request("GET", f"{API}/repos/{repo}/actions/runs/{run_id}/artifacts", token).json()
    artifact = next((a for a in data.get("artifacts", [])
                     if a.get("name") == "rendered-videos-encrypted" and not a.get("expired")), None)
    if not artifact:
        raise RuntimeError("ไม่พบ Artifact rendered-videos-encrypted — ตรวจสอบว่า Workflow มีขั้น Upload encrypted rendered videos")
    response = requests.get(artifact["archive_download_url"], headers=api_headers(token), timeout=(30, 900))
    if not response.ok:
        raise RuntimeError(f"ดาวน์โหลด Artifact ไม่สำเร็จ: HTTP {response.status_code}")
    import io
    with zipfile.ZipFile(io.BytesIO(response.content)) as artifact_zip:
        encrypted_name = next((n for n in artifact_zip.namelist()
                               if n.rsplit("/", 1)[-1] == "rendered-videos.zip.enc"), None)
        if not encrypted_name:
            raise RuntimeError("Artifact ไม่มีไฟล์ rendered-videos.zip.enc")
        encrypted_output = artifact_zip.read(encrypted_name)
    output_zip = decrypt_bytes(encrypted_output, key_hex)
    out = ROOT / "output" / f"cloud-render-{run_id}"
    files = _safe_extract_rendered_zip(output_zip, out)
    print("\n[สำเร็จ] ดาวน์โหลด Artifact และถอดรหัสกลับมายังเครื่องแล้ว")
    print(f"โฟลเดอร์ผลลัพธ์: {out}")
    print(f"จำนวนวิดีโอที่ได้รับกลับ: {len(files)}")
    for file_path in files:
        print(f"  [MP4] {file_path.relative_to(out)} ({file_path.stat().st_size:,} bytes)")
    return files


def cleanup_release(repo, token, release_id, tag):
    if release_id:
        SESSION.delete(f"{API}/repos/{repo}/releases/{release_id}",
                       headers=api_headers(token), timeout=30)
    SESSION.delete(f"{API}/repos/{repo}/git/refs/tags/{tag}",
                   headers=api_headers(token), timeout=30)


def main():
    repo = token = secret_name = None
    release_id = None
    archive = ROOT / "music-loop-input.zip"
    encrypted_archive = ROOT / "music-loop-input.zip.enc"
    workflow_started = False
    workflow_completed = False
    secret_created = False
    try:
        repo, token, branch = connect_and_validate()
        print(f"ตรวจสอบสิทธิ์ Repository ผ่าน: {repo}")
        try:
            preflight_secret_write(repo, token)
        except Exception as exc:
            message = str(exc)
            if "403" in message or "Resource not accessible" in message:
                raise RuntimeError(
                    "Token ไม่มีสิทธิ์เขียน Repository Secrets. ตรวจสอบ Fine-grained token "
                    "ว่าเลือก Repository music-loop-video-compiler-v4 และตั้ง "
                    "Repository permissions > Secrets เป็น Read and write. "
                    "หากแก้ Token แล้วเลือก Edit GitHub Key ได้ทันที. รายละเอียดเดิม: " + message
                ) from exc
            raise
        source = input(f"โฟลเดอร์ไฟล์ต้นทาง [{ROOT / 'input'}]: ").strip() or str(ROOT / "input")
        archive, count = make_input_zip(source)
        quality = input("ความละเอียด 720p/1080p [720p]: ").strip() or "720p"
        if quality not in ("720p", "1080p"):
            raise ValueError("ความละเอียดไม่ถูกต้อง")
        preset = input("FFmpeg preset [veryfast]: ").strip() or "veryfast"
        if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium"}:
            raise ValueError("Preset ไม่ถูกต้อง")

        key_hex = secrets.token_hex(32)
        encrypted_archive.write_bytes(encrypt_bytes(archive.read_bytes(), key_hex))
        archive.unlink(missing_ok=True)
        tag = "cloud-input-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        secret_name = "INPUT_KEY_" + re.sub(r"[^A-Za-z0-9_]", "_", tag).upper()
        print(f"พบไฟล์สื่อ {count} ไฟล์ กำลังเข้ารหัสและส่งไป GitHub...")
        set_repo_secret(repo, token, secret_name, key_hex)
        secret_created = True
        release = create_release(repo, token, tag)
        release_id = release["id"]
        upload_release_asset(release, encrypted_archive, token)
        encrypted_archive.unlink(missing_ok=True)
        started_at = datetime.now(timezone.utc)
        dispatch(repo, token, tag, secret_name, quality, preset, branch)
        workflow_started = True
        run_id, conclusion, run_url = wait_for_run(repo, token, started_at)
        workflow_completed = True
        if conclusion != "success":
            raise RuntimeError(f"GitHub Actions ไม่สำเร็จ: {conclusion}. เปิด Log: {run_url}")
        returned_files = download_and_decrypt_artifact(repo, token, run_id, key_hex)
        print("\n" + "=" * 58)
        print("CLOUD RENDER COMPLETE — FILES RETURNED TO THIS DEVICE")
        print(f"GitHub Actions: {run_url}")
        print(f"ได้รับไฟล์กลับมาแล้ว {len(returned_files)} ไฟล์")
        print(f"ตำแหน่ง: {ROOT / 'output' / f'cloud-render-{run_id}'}")
        print("=" * 58)
        return 0
    except KeyboardInterrupt:
        print("\nยกเลิกการรอจากเครื่องนี้ (Workflow บน GitHub อาจยังทำงานต่อ)")
        return 130
    except Exception as exc:
        print(f"\n[ERROR] {exc}")
        return 1
    finally:
        archive.unlink(missing_ok=True)
        encrypted_archive.unlink(missing_ok=True)
        safe_to_cleanup = (not workflow_started) or workflow_completed
        if repo and token and secret_name and secret_created and safe_to_cleanup:
            try:
                delete_repo_secret(repo, token, secret_name)
            except Exception as cleanup_error:
                print(f"[WARNING] ไม่สามารถลบ Secret ชั่วคราวได้: {cleanup_error}")
        if repo and token and "tag" in locals() and safe_to_cleanup:
            try:
                cleanup_release(repo, token, release_id, tag)
            except Exception:
                pass
        elif workflow_started and not workflow_completed:
            print("[WARNING] Workflow ยังไม่ยืนยันว่าจบ จึงเก็บ Secret/ไฟล์เข้ารหัสไว้ชั่วคราวเพื่อไม่ให้การ Render ที่กำลังทำงานเสียหาย")


if __name__ == "__main__":
    raise SystemExit(main())
