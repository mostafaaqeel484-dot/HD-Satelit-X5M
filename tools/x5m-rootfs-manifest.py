#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Create a signed X5M rootfs OTA manifest; private key stays in CI secret storage."""
import argparse
import base64
import hashlib
import json
import os
import re
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


SCOPE = "x5m-rootfs.json"
PREFIX = b"HDSATELIT-SEMNATURA-1\x00"
TRUST_FILE = Path("enigma2/lib/python/Components/HdsSemnatura.py")
RELEASE_REPO = "mostafaaqeel484-dot/HD-Satelit-X5M"


def trusted_public_keys():
    text = TRUST_FILE.read_text(encoding="utf-8")
    rows = re.findall(r"\('([0-9a-f]{16})', '([0-9a-f]{64})',", text)
    return {key_id: bytes.fromhex(public) for key_id, public in rows}


def load_private_key(value):
    if not value:
        raise SystemExit("HDS_X5M_OTA_SIGNING_KEY is not configured")
    if value.startswith("-----BEGIN"):
        key = serialization.load_pem_private_key(value.encode(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise SystemExit("OTA signing key is not Ed25519")
        return key
    try:
        raw = bytes.fromhex(value.strip())
    except ValueError:
        raise SystemExit("OTA signing key must be a PEM Ed25519 key or a 32-byte hex seed")
    if len(raw) != 32:
        raise SystemExit("OTA Ed25519 seed must be exactly 32 bytes")
    return Ed25519PrivateKey.from_private_bytes(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--kernel-release", required=True)
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--minimum-boot-version", default="0.9.8")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--signature", required=True)
    args = parser.parse_args()

    if not re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){2,3}", args.version):
        raise SystemExit("invalid image version")
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", args.kernel_release):
        raise SystemExit("invalid kernel release")
    if args.release_tag != "x5m-" + args.version:
        raise SystemExit("X5M release tag must match the manifest version")

    archive = Path(args.archive)
    if not archive.is_file() or archive.stat().st_size <= 0:
        raise SystemExit("rootfs archive is missing or empty")
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    private = load_private_key(os.environ.get("HDS_X5M_OTA_SIGNING_KEY", ""))
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    key_id = hashlib.sha256(public).hexdigest()[:16]
    if trusted_public_keys().get(key_id) != public:
        raise SystemExit("configured OTA signing key does not match a public key trusted by HdsSemnatura.py")

    manifest = {
        "format": 1,
        "machine": "hdsx5m",
        "version": args.version,
        "kernel_release": args.kernel_release,
        "minimum_boot_version": args.minimum_boot_version,
        "rootfs": {
            "url": "https://github.com/%s/releases/download/%s/x5m-rootfs.tar.bz2" % (RELEASE_REPO, args.release_tag),
            "sha256": digest.hexdigest(),
            "size": archive.stat().st_size,
        },
    }
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8")
    signed = PREFIX + SCOPE.encode("ascii") + b"\x00" + raw
    signature = private.sign(signed)
    signature_text = "hdsatelit-semnatura 1 %s\ned25519 %s %s\n" % (
        SCOPE, key_id, base64.b64encode(signature).decode("ascii")
    )
    Path(args.manifest).write_bytes(raw)
    Path(args.signature).write_text(signature_text, encoding="ascii")
    print("Signed X5M OTA manifest", args.version, "with trusted key", key_id)
    print("Rootfs SHA-256:", digest.hexdigest())


if __name__ == "__main__":
    main()
