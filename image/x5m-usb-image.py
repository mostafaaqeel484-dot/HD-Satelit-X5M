#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Build the removable-media layout used by the original amlx5m boot system.
#
# This tool ONLY creates regular image files. It never opens /dev/* and never
# flashes a physical disk. A separate, deliberate user action is required to
# write the finished .img to a USB stick.

from __future__ import annotations

import argparse
import hashlib
import glob
import json
import math
import os
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import uuid
import zipfile
import urllib.request
from pathlib import Path, PurePosixPath

SECTOR = 512
ALIGN_SECTORS = 2048
KERNEL_PART_BYTES = 64 * 1024 * 1024
BOOT_PAGE = 2048
KERNEL_ADDRS = (0x02000000, 0x01000000)
RECOVERY_ADDRS = (0x10000000, 0x18000000)
MIB = 1024 * 1024


def fail(message: str) -> None:
    raise SystemExit(f"x5m-usb-image: ERROR: {message}")


def run(args: list[str], *, input_text: str | None = None) -> str:
    try:
        p = subprocess.run(
            args, input=input_text, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=True
        )
    except FileNotFoundError:
        fail(f"required host tool not found: {args[0]}")
    except subprocess.CalledProcessError as e:
        fail(f"command failed ({' '.join(args)}):\n{e.stdout}")
    return p.stdout


def need_tools() -> None:
    for tool in ("sfdisk", "mkfs.vfat", "mcopy", "mmd", "mke2fs", "tar"):
        if shutil.which(tool) is None:
            fail(f"install the host tool '{tool}' before building the USB image")


def safe_input(root: Path, value: str, label: str, required: bool = True) -> Path | None:
    if not value:
        if required:
            fail(f"missing '{label}' in the build JSON")
        return None
    p = Path(value)
    if not p.is_absolute():
        p = root / p
    raw = str(p)
    if any(ch in raw for ch in "*?["):
        matches = sorted(Path(name).resolve() for name in glob.glob(raw) if Path(name).is_file())
        if len(matches) > 1:
            fail(f"{label} pattern matched more than one file; narrow the pattern: " +
                 ", ".join(str(x) for x in matches))
        p = matches[0] if matches else p
    else:
        p = p.resolve()
    if not p.is_file():
        if required:
            fail(f"{label} input does not exist: {p}")
        return None
    return p


def download_checked(url: str, destination: Path, expected_sha256: str) -> Path:
    if not url.startswith("https://"):
        fail("kernel_url must use HTTPS")
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_sha256):
        fail("kernel_sha256 must be a full 64-character SHA-256")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".partial")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=90) as response, partial.open("wb") as out:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
    except Exception as e:
        partial.unlink(missing_ok=True)
        fail(f"could not download the X5M boot kernel: {e}")
    actual = digest.hexdigest()
    if actual.lower() != expected_sha256.lower():
        partial.unlink(missing_ok=True)
        fail(f"downloaded kernel SHA-256 mismatch: expected {expected_sha256}, got {actual}")
    os.replace(partial, destination)
    return destination


def file_prefix(path: Path, amount: int = 1024 * 1024) -> bytes:
    with path.open("rb") as stream:
        return stream.read(amount)


def output_path(root: Path, value: str, label: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = root / p
    # Resolve parent symlinks as well: a seemingly harmless output path must not
    # redirect into /dev, /sys or /proc.
    p = p.resolve(strict=False)
    if str(p).startswith(("/dev/", "/sys/", "/proc/")):
        fail(f"{label} must be a regular file path, never a device path: {p}")
    if p.exists() and stat.S_ISBLK(p.stat().st_mode):
        fail(f"refusing block-device output: {p}")
    return p


def check_boot_image(path: Path, addresses: tuple[int, int], label: str) -> bytes:
    data = path.read_bytes()
    if len(data) < BOOT_PAGE or data[:8] != b"ANDROID!":
        fail(f"{label} is not an Android boot image v0: {path}")
    kernel_size, kernel_addr, ramdisk_size, ramdisk_addr, second_size = struct.unpack_from(
        "<5I", data, 8
    )
    page_size = struct.unpack_from("<I", data, 36)[0]
    if page_size != BOOT_PAGE:
        fail(f"{label} has page size {page_size}; amlx5m requires {BOOT_PAGE}")
    if (kernel_addr, ramdisk_addr) != addresses:
        fail(
            f"{label} load addresses are {kernel_addr:#x}/{ramdisk_addr:#x}; "
            f"expected {addresses[0]:#x}/{addresses[1]:#x}"
        )
    needed = (
        BOOT_PAGE
        + ((kernel_size + BOOT_PAGE - 1) // BOOT_PAGE) * BOOT_PAGE
        + ((ramdisk_size + BOOT_PAGE - 1) // BOOT_PAGE) * BOOT_PAGE
        + ((second_size + BOOT_PAGE - 1) // BOOT_PAGE) * BOOT_PAGE
    )
    if len(data) < needed:
        fail(f"{label} is truncated: {len(data)} bytes, expected at least {needed}")
    cmdline = data[64:576].split(b"\0", 1)[0]
    if b"amlx5m=1" not in cmdline.split():
        fail(f"{label} does not contain the amlx5m kernel marker")
    sha = hashlib.sha1()
    offset = BOOT_PAGE
    for size in (kernel_size, ramdisk_size, second_size):
        sha.update(data[offset:offset + size])
        sha.update(struct.pack("<I", size))
        offset += ((size + BOOT_PAGE - 1) // BOOT_PAGE) * BOOT_PAGE
    if sha.digest() != data[576:596]:
        fail(f"{label} has an invalid Android boot-image SHA-1 id")
    if len(data) > KERNEL_PART_BYTES:
        fail(f"{label} is larger than the original 64 MiB kernel partition")
    return data[:needed]


def inspect_rootfs_tar(path: Path) -> int:
    total = 0
    has_init = False
    try:
        with tarfile.open(path, "r:*") as tf:
            for m in tf:
                member = PurePosixPath(m.name)
                if member.is_absolute() or ".." in member.parts:
                    fail(f"unsafe path in rootfs archive: {m.name}")
                normal = str(member).lstrip("./")
                if normal == "sbin/init" or normal.endswith("/sbin/init"):
                    has_init = True
                if m.isfile():
                    total += m.size
    except (tarfile.TarError, OSError) as e:
        fail(f"cannot read rootfs archive {path}: {e}")
    if not has_init:
        fail("rootfs archive does not contain sbin/init")
    return total


def copy_to_fat(image: Path, source: Path, destination: str) -> None:
    run(["mcopy", "-o", "-i", str(image), str(source), f"::{destination}"])


def align(value: int, unit: int = ALIGN_SECTORS) -> int:
    return ((value + unit - 1) // unit) * unit


def write_at(disk: Path, source: Path, sector: int) -> None:
    with source.open("rb") as src, disk.open("r+b") as dst:
        dst.seek(sector * SECTOR)
        shutil.copyfileobj(src, dst, length=4 * MIB)
        dst.flush()
        os.fsync(dst.fileno())


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Create a regular .img/.img.zip using the original amlx5m USB layout."
    )
    ap.add_argument("--config", default="image/hdsx5m-build-image.json",
                    help="JSON build configuration (paths are relative to the project root)")
    args = ap.parse_args()

    project = Path(__file__).resolve().parents[1]
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = project / config_path
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"cannot read build configuration {config_path}: {e}")

    need_tools()
    if os.geteuid() != 0:
        fail("run this image-construction step as root so numeric rootfs ownership is preserved")

    rootfs = safe_input(project, cfg.get("rootfs", ""), "rootfs")
    dtb_path = safe_input(project, cfg.get("dtb", ""), "dtb")
    recovery_path = safe_input(project, cfg.get("recovery", ""), "recovery", False)

    work_parent_value = str(cfg.get("work", "work/x5m-usb-image-work"))
    work_parent = Path(work_parent_value)
    if not work_parent.is_absolute():
        work_parent = project / work_parent
    work_parent.mkdir(parents=True, exist_ok=True)

    kernel_path = safe_input(project, cfg.get("kernel", ""), "kernel", False)
    if kernel_path is None:
        kernel_name = str(cfg.get("kernel", "work/x5m-input/amlx5m-kernel.img"))
        candidate = Path(kernel_name)
        if not candidate.is_absolute():
            candidate = project / candidate
        url = str(cfg.get("kernel_url", "")).strip()
        checksum = str(cfg.get("kernel_sha256", "")).strip()
        if not url:
            fail("kernel file is missing and kernel_url is not configured")
        kernel_path = download_checked(url, candidate, checksum)
    expected_kernel_sha = str(cfg.get("kernel_sha256", "")).strip()
    if expected_kernel_sha:
        actual_kernel_sha = hashlib.sha256(kernel_path.read_bytes()).hexdigest()
        if actual_kernel_sha.lower() != expected_kernel_sha.lower():
            fail(f"kernel file SHA-256 mismatch: expected {expected_kernel_sha}, got {actual_kernel_sha}")
    dtb_original = safe_input(project, cfg.get("dtb_original", ""), "dtb_original", False)
    marker_input = safe_input(project, cfg.get("amlx5m_id", ""), "amlx5m_id", False)
    bootconfig_input = safe_input(project, cfg.get("bootconfig", ""), "bootconfig", False)

    kernel = check_boot_image(kernel_path, KERNEL_ADDRS, "kernel.img")
    if recovery_path:
        recovery = check_boot_image(recovery_path, RECOVERY_ADDRS, "recovery.img")
    else:
        # The upstream updater creates recovery.img from kernel.img by changing only
        # the load addresses; those header fields are not part of the image SHA-1 id.
        recovery = bytearray(kernel)
        struct.pack_into("<I", recovery, 12, RECOVERY_ADDRS[0])
        struct.pack_into("<I", recovery, 20, RECOVERY_ADDRS[1])
        recovery = bytes(recovery)
    if not dtb_path.stat().st_size:
        fail("dtb.img is empty; provide the device tree for the exact S905X5M receiver")

    image_name = str(cfg.get("image_name", "")).strip()
    if not image_name or Path(image_name).name != image_name or not image_name.endswith(".img"):
        fail("image_name must be a plain filename ending in .img")
    zip_path = output_path(project, str(cfg.get("output", "")), "output")
    raw_path = zip_path.parent / image_name
    for p in (zip_path, raw_path):
        if p.exists():
            fail(f"output already exists; move it away before rebuilding: {p}")
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    boot_mib = int(cfg.get("boot_partition_mib", 256))
    data_min_mib = int(cfg.get("data_min_mib", 768))
    if boot_mib < 96:
        fail("boot_partition_mib must be at least 96 MiB (kernel, recovery, DTB and scripts)")
    if data_min_mib < 512:
        fail("data_min_mib must be at least 512 MiB")

    expanded_rootfs = inspect_rootfs_tar(rootfs)
    data_mib = max(data_min_mib, math.ceil((expanded_rootfs * 1.25 + 128 * MIB) / MIB))
    boot_sectors = boot_mib * MIB // SECTOR
    kernel_sectors = KERNEL_PART_BYTES // SECTOR
    p1_start = ALIGN_SECTORS
    p2_start = align(p1_start + boot_sectors)
    p3_start = align(p2_start + kernel_sectors)
    p3_sectors = data_mib * MIB // SECTOR
    total_sectors = p3_start + p3_sectors

    data_uuid = str(uuid.uuid4())
    signature = hashlib.sha256(
        file_prefix(rootfs) + kernel + file_prefix(dtb_path)
    ).hexdigest()[:8]

    with tempfile.TemporaryDirectory(prefix="hdsx5m-", dir=work_parent) as temp:
        work = Path(temp)
        slot_root = work / "data-root"
        slot1 = slot_root / "linuxrootfs1"
        slot1.mkdir(parents=True)
        for n in (2, 3, 4):
            (slot_root / f"linuxrootfs{n}").mkdir()
        (slot_root / "amlx5m").mkdir()
        (slot_root / "amlx5m" / "tries").write_text("0\n", encoding="ascii")
        # Slot 1 is the factory-installed image and the initial rollback target.
        (slot_root / "amlx5m" / "good-slot").write_text("1\n", encoding="ascii")

        # The HDSatelit rootfs is stored as slot 1 inside data partition 3.
        run(["tar", "--numeric-owner", "--same-owner", "-xpf", str(rootfs),
             "-C", str(slot1)])

        if not os.path.lexists(slot1 / "sbin" / "init"):
            fail("extracted HDSatelit rootfs has no /sbin/init")

        data_image = work / "data-partition.img"
        with data_image.open("wb") as f:
            f.truncate(p3_sectors * SECTOR)
        run([
            "mke2fs", "-q", "-F", "-t", "ext4", "-m", "0",
            "-L", "AMLX5DATA", "-U", data_uuid, "-d", str(slot_root),
            str(data_image)
        ])

        boot_image = work / "boot-partition.img"
        with boot_image.open("wb") as f:
            f.truncate(boot_sectors * SECTOR)
        run(["mkfs.vfat", "-F", "32", "-n", "AMLX5BOOT", str(boot_image)])
        run(["mmd", "-i", str(boot_image), "::/amlx5m"])

        marker = work / "amlx5m.id"
        if marker_input:
            shutil.copy2(marker_input, marker)
        else:
            version = (project / "boot/amlx5m/VERSION").read_text(encoding="ascii").strip()
            marker.write_text(f"amlx5m {version}\n", encoding="ascii")

        copy_to_fat(boot_image, marker, "/amlx5m/amlx5m.id")
        kernel_file = work / "kernel.img"
        kernel_file.write_bytes(kernel)
        copy_to_fat(boot_image, kernel_file, "/amlx5m/kernel.img")
        recovery_file = work / "recovery.img"
        recovery_file.write_bytes(recovery)
        copy_to_fat(boot_image, recovery_file, "/recovery.img")
        copy_to_fat(boot_image, dtb_path, "/dtb.img")
        if dtb_original:
            copy_to_fat(boot_image, dtb_original, "/dtb-original.img")

        # Generate the exact upstream U-Boot legacy script and cfgload files.
        script_dir = work / "script"
        run([
            sys.executable,
            str(project / "boot/amlx5m/tools/mkscript.py"),
            str(project / "boot/amlx5m/boot/aml_autoscript.txt"),
            str(script_dir)
        ])
        for name in ("aml_autoscript", "cfgload", "cfgload_env"):
            copy_to_fat(boot_image, script_dir / name, f"/{name}")

        timeout = work / "bootconfig.txt"
        if bootconfig_input:
            shutil.copy2(bootconfig_input, timeout)
        else:
            timeout.write_text("# amlx5m boot menu\n timeout=20\n", encoding="ascii")
        copy_to_fat(boot_image, timeout, "/bootconfig.txt")

        startup1 = (
            f"root=UUID={data_uuid} rootsubdir=linuxrootfs1 kernel=/dev/sda2 "
            "kernelpolicy=slot1 rootfstype=ext4 rw rootwait\n"
        )
        for n in (1, 2, 3, 4):
            record = startup1.replace("linuxrootfs1", f"linuxrootfs{n}")
            f = work / f"STARTUP_{n}"
            f.write_text(record, encoding="ascii")
            copy_to_fat(boot_image, f, f"/STARTUP_{n}")
        for name, content in (
            ("STARTUP", startup1),
            ("STARTUP_ANDROID", "bootcmd=amlx5m android\n"),
            ("STARTUP_RECOVERY", "bootcmd=amlx5m recovery\n"),
            ("cmdline.txt", startup1),
        ):
            f = work / name
            f.write_text(content, encoding="ascii")
            copy_to_fat(boot_image, f, f"/{name}")

        kernel_partition = work / "kernel-partition.img"
        with kernel_partition.open("wb") as f:
            f.truncate(KERNEL_PART_BYTES)
        with kernel_partition.open("r+b") as f:
            f.write(kernel)
            f.flush()
            os.fsync(f.fileno())

        disk = work / image_name
        with disk.open("wb") as f:
            f.truncate(total_sectors * SECTOR)
        partition_table = (
            "label: dos\n"
            f"label-id: 0x{signature}\n"
            "unit: sectors\n\n"
            f"start={p1_start}, size={boot_sectors}, type=c\n"
            f"start={p2_start}, size={kernel_sectors}, type=da\n"
            f"start={p3_start}, size={p3_sectors}, type=83\n"
        )
        run(["sfdisk", str(disk)], input_text=partition_table)
        run(["sfdisk", "--verify", str(disk)])
        write_at(disk, boot_image, p1_start)
        write_at(disk, kernel_partition, p2_start)
        write_at(disk, data_image, p3_start)

        # Re-check the recorded DOS partition geometry before producing the archive.
        dump = run(["sfdisk", "--dump", str(disk)])
        if "type=c" not in dump or "type=da" not in dump or dump.count("type=83") != 1:
            fail("partition table check failed; expected FAT32 + raw kernel type 0xDA + ext4 data")

        raw_tmp = raw_path.with_suffix(raw_path.suffix + ".partial")
        shutil.copy2(disk, raw_tmp)
        os.replace(raw_tmp, raw_path)

        zip_tmp = zip_path.with_suffix(zip_path.suffix + ".partial")
        with zipfile.ZipFile(zip_tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            z.write(raw_path, arcname=image_name)
        os.replace(zip_tmp, zip_path)

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sha_file = zip_path.with_suffix(zip_path.suffix + ".sha256")
    sha_file.write_text(f"{digest}  {zip_path.name}\n", encoding="ascii")

    print("X5M removable-media image created:")
    print(f"  image:       {raw_path}")
    print(f"  archive:     {zip_path}")
    print(f"  sha256:      {digest}")
    print(f"  partition 1: FAT32 AMLX5BOOT, start {p1_start}, size {boot_mib} MiB")
    print(f"  partition 2: raw kernel, start {p2_start}, size 64 MiB")
    print(f"  partition 3: ext4 AMLX5DATA, start {p3_start}, size {data_mib} MiB")
    print("  partition 4: not pre-created; x5m-hdd may create it from remaining USB space")
    print("No physical disk was opened or written.")


if __name__ == "__main__":
    main()
