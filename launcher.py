#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Termux launcher for local and GitHub Actions rendering."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "scripts" / "render_engine.py"


def run_local():
    print("\n=== LOCAL RENDER ===")
    source = input("โฟลเดอร์ต้นทาง [./input]: ").strip() or str(ROOT / "input")
    quality = input("ความละเอียด 720p/1080p [720p]: ").strip().lower() or "720p"
    if quality not in ("720p", "1080p"):
        print("เลือกได้เฉพาะ 720p หรือ 1080p")
        return 2
    recursive = input("สแกนโฟลเดอร์ย่อยหรือไม่? (Y/n) [Y]: ").strip().lower() != "n"
    force = input("เขียนทับไฟล์เดิมหรือไม่? (y/N) [N]: ").strip().lower() == "y"
    cmd = [sys.executable, str(ENGINE), "--input", source,
           "--output", str(ROOT / "output"), "--quality", quality]
    cmd.append("--recursive" if recursive else "--no-recursive")
    if force:
        cmd.append("--force")
    return subprocess.call(cmd)


def run_cloud():
    from cloud_render import main as cloud_main
    return cloud_main()


def main():
    parser = argparse.ArgumentParser(description="Music Loop Video Compiler V4")
    parser.add_argument("mode", nargs="?", choices=("local", "cloud", "reset-key", "resume"))
    args = parser.parse_args()
    if args.mode == "local":
        return run_local()
    if args.mode == "cloud":
        return run_cloud()
    if args.mode == "resume":
        from cloud_render import resume_download
        return resume_download()
    if args.mode == "reset-key":
        from cloud_render import reset_key
        reset_key()
        return 0

    print("=" * 58)
    print(" MUSIC LOOP VIDEO COMPILER V4")
    print(" Local Render + GitHub Actions Cloud Render")
    print("=" * 58)
    print("1. Local Render (ประมวลผลบนมือถือ)")
    print("2. GitHub Actions Render (ประมวลผลบน GitHub)")
    print("3. Reset GitHub Key")
    print("0. Exit")
    choice = input("เลือกเมนู: ").strip()
    if choice == "1":
        return run_local()
    if choice == "2":
        return run_cloud()
    if choice == "3":
        from cloud_render import reset_key
        reset_key()
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
