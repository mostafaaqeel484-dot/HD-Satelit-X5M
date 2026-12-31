#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate and safely stage the exact S905X5M video-TEE payload."""
import argparse
import hashlib
import struct
import tarfile
from pathlib import Path, PurePosixPath

VIDEO_FILES = {
    "tee-supplicant": "e448b853e10221401986c9ed3cd6b2875bfa15e7387f7805896552106d05b549",
    "tee_preload_fw": "d223f85dd393fa6c1d7b866ee14b4c481daded7c6055d883f058fd5e2fa93a26",
    "libteec.so.1.0.0": "4eaa8f2e9078da3f90d94c75230681a998017d7d28839243205e71399c41dd4c",
    "libtee_preload_fw.so": "134d9644aa19c70bf6aaf14e9d44ea5a39e87cc00f1c3e3b2c96e90b911b89f6",
    "526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta": "091723ef41536b1d38b415829b5537154dee5462632e850417c958ee0eccc0c1",
    "video_ucode.bin": "aad213face79daac58632bd2624ceb0f8410be2d4dce1444b3c13e1dee0907b4",
}
EXECUTABLES = {"tee-supplicant", "tee_preload_fw"}

def regular_members(archive):
    with tarfile.open(archive, "r:gz") as tf:
        entries = []
        for member in tf.getmembers():
            if member.isfile():
                stream = tf.extractfile(member)
                entries.append((member, stream.read()))
        return entries

def list_archive(archive):
    entries = regular_members(archive)
    if not entries:
        raise SystemExit(f"{archive}: no regular files found")
    for member, data in entries:
        print(f"{member.name}\t{len(data)}\t{hashlib.sha256(data).hexdigest()}")
    print(f"{archive}: {len(entries)} regular file(s)")

def extract_video(archive, destination):
    found = {}
    for member, data in regular_members(archive):
        name = PurePosixPath(member.name).name
        if name not in VIDEO_FILES:
            continue
        if name in found:
            raise SystemExit(f"{archive}: duplicate payload basename: {name}")
        digest = hashlib.sha256(data).hexdigest()
        if digest != VIDEO_FILES[name]:
            raise SystemExit(f"{archive}: SHA-256 mismatch for {name}: {digest}")
        found[name] = data
    missing = sorted(set(VIDEO_FILES) - set(found))
    if missing:
        raise SystemExit(f"{archive}: missing required S905X5M TEE files: {', '.join(missing)}")
    target = Path(destination)
    target.mkdir(parents=True, exist_ok=True)
    for name, data in found.items():
        path = target / name
        path.write_bytes(data)
        path.chmod(0o755 if name in EXECUTABLES else 0o644)
        print(f"verified and installed {name} ({len(data)} bytes)")
    print(f"Verified all {len(found)} S905X5M video-TEE payloads")

def check_dtb(filename):
    data = Path(filename).read_bytes()
    if len(data) != 90240:
        raise SystemExit(f"{filename}: unexpected DTB size {len(data)}")
    magic, total_size = struct.unpack(">II", data[:8])
    if magic != 0xD00DFEED or total_size != len(data):
        raise SystemExit(f"{filename}: invalid flattened-device-tree header")
    if b"s7d_s905x5m_bm201-4g" not in data:
        raise SystemExit(f"{filename}: expected S905X5M BM201 compatible string not found")
    print(f"{filename}: S905X5M BM201 DTB verified ({len(data)} bytes)")

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list"); p.add_argument("archive")
    p = sub.add_parser("extract-video"); p.add_argument("archive"); p.add_argument("destination")
    p = sub.add_parser("check-dtb"); p.add_argument("dtb")
    args = parser.parse_args()
    if args.command == "list": list_archive(args.archive)
    elif args.command == "extract-video": extract_video(args.archive, args.destination)
    elif args.command == "check-dtb": check_dtb(args.dtb)

if __name__ == "__main__":
    main()
