#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Encrypt/decrypt render bundles with AES-256-GCM."""

import io
import os
import sys
import zipfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def encrypt_bytes(data: bytes, key_hex: str) -> bytes:
    key = bytes.fromhex(key_hex)
    if len(key) != 32:
        raise ValueError("Encryption key must be 32 bytes")
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, data, None)


def decrypt_bytes(data: bytes, key_hex: str) -> bytes:
    key = bytes.fromhex(key_hex)
    if len(key) != 32 or len(data) < 29:
        raise ValueError("Invalid encrypted bundle")
    return AESGCM(key).decrypt(data[:12], data[12:], None)


def zip_directory(source: Path) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as zf:
        for path in source.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(source).as_posix())
    return stream.getvalue()


def main():
    if len(sys.argv) != 5:
        raise SystemExit("Usage: secure_bundle.py encrypt-file|decrypt-file|encrypt-dir SOURCE DEST KEY_HEX")
    mode, source, dest, key = sys.argv[1:]
    src, dst = Path(source), Path(dest)
    if mode == "encrypt-file":
        payload = src.read_bytes()
        dst.write_bytes(encrypt_bytes(payload, key))
    elif mode == "decrypt-file":
        dst.write_bytes(decrypt_bytes(src.read_bytes(), key))
    elif mode == "encrypt-dir":
        dst.write_bytes(encrypt_bytes(zip_directory(src), key))
    else:
        raise SystemExit("Unknown mode")


if __name__ == "__main__":
    main()
