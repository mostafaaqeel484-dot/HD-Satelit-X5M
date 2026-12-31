# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Safe staging of a verified HD Satelit X5M rootfs archive into an inactive slot.

This module deliberately does not select the new slot. The caller must verify the
signed release manifest, install the archive here, then mark the slot pending and
change STARTUP only after this function returns successfully.
"""
import hashlib
import os
import posixpath
import re
import shutil
import subprocess
import tarfile

SLOTS = (1, 2, 3, 4)
MAX_ARCHIVE_BYTES = 4 * 1024 * 1024 * 1024
MAX_EXPANDED_BYTES = 6 * 1024 * 1024 * 1024
MODEL_MARKER = "etc/hdsatelit-model"
STAGE_MARKER = ".hds-rootfs-staging"


class RootfsError(ValueError):
    pass


def _normal_name(name):
    if not isinstance(name, str) or "\x00" in name or name.startswith("/"):
        raise RootfsError("archive contains an absolute or invalid path")
    while name.startswith("./"):
        name = name[2:]
    clean = posixpath.normpath(name)
    if clean in ("", "."):
        return ""
    if clean == ".." or clean.startswith("../"):
        raise RootfsError(f"archive path escapes rootfs: {name}")
    return clean


def _check_link(name, target, hard=False):
    if not target or target.startswith("/") or "\x00" in target:
        raise RootfsError(f"unsafe link target in rootfs archive: {name}")
    base = "" if hard else posixpath.dirname(name)
    resolved = posixpath.normpath(posixpath.join(base, target))
    if resolved == ".." or resolved.startswith("../"):
        raise RootfsError(f"link escapes rootfs: {name} -> {target}")


def inspect_archive(archive, expected_sha256, expected_size, kernel_release,
                    machine="hdsx5m"):
    """Check digest, archive paths, machine marker and exact kernel module ABI."""
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(expected_sha256 or "")):
        raise RootfsError("release manifest has no valid SHA-256")
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", str(kernel_release or "")):
        raise RootfsError("invalid kernel release in rootfs manifest")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", str(machine or "")):
        raise RootfsError("invalid machine name in rootfs manifest")
    try:
        expected_size = int(expected_size)
    except (TypeError, ValueError):
        raise RootfsError("release manifest has no valid archive size")
    size = os.path.getsize(archive)
    if size <= 0 or size > MAX_ARCHIVE_BYTES or size != expected_size:
        raise RootfsError("rootfs archive size does not match the signed manifest")
    digest = hashlib.sha256()
    with open(archive, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest().lower() != expected_sha256.lower():
        raise RootfsError("rootfs archive SHA-256 mismatch")

    names = set()
    expanded = 0
    has_init = False
    has_modules = False
    model_text = None
    try:
        with tarfile.open(archive, "r:*") as tar:
            for member in tar:
                name = _normal_name(member.name)
                if not name:
                    continue
                if name == STAGE_MARKER:
                    raise RootfsError("archive uses a reserved staging path")
                if name in names:
                    raise RootfsError(f"duplicate path in rootfs archive: {name}")
                names.add(name)
                if member.issym():
                    _check_link(name, member.linkname)
                elif member.islnk():
                    _check_link(name, member.linkname, hard=True)
                elif not (member.isfile() or member.isdir() or member.ischr() or
                          member.isblk() or member.isfifo()):
                    raise RootfsError(f"unsupported archive entry: {name}")
                if member.isfile():
                    expanded += member.size
                    if expanded > MAX_EXPANDED_BYTES:
                        raise RootfsError("expanded rootfs is larger than the supported safety limit")
                if name == "sbin/init":
                    has_init = True
                if name == f"lib/modules/{kernel_release}" or name.startswith(f"lib/modules/{kernel_release}/"):
                    has_modules = True
                if name == MODEL_MARKER:
                    if not member.isfile():
                        raise RootfsError("X5M model marker is not a regular file")
                    source = tar.extractfile(member)
                    model_text = source.read(64 * 1024).decode("utf-8", "replace") if source else ""
    except (tarfile.TarError, OSError) as error:
        raise RootfsError(f"cannot inspect rootfs archive: {error}")

    if not has_init:
        raise RootfsError("rootfs archive has no /sbin/init")
    if not has_modules:
        raise RootfsError(f"rootfs archive has no modules for kernel {kernel_release}")
    if model_text is None or not re.search(rf"(?m)^machine={re.escape(machine)}\s*$", model_text):
        raise RootfsError(f"rootfs model marker does not identify {machine}")
    return {"sha256": digest.hexdigest(), "archive_size": size, "expanded_size": expanded}


def install_archive(archive, data_root, slot, active_slot, good_slot,
                    expected_sha256, expected_size, kernel_release,
                    machine="hdsx5m", log=print):
    """Extract to a hidden staging directory and atomically publish an inactive slot.

    The destination must be empty. Existing active and confirmed-good slots are never
    modified. No boot record is changed by this function.
    """
    if slot not in SLOTS or slot in (active_slot, good_slot):
        raise RootfsError("refusing to write the active or confirmed-good slot")
    info = inspect_archive(archive, expected_sha256, expected_size, kernel_release, machine)
    root = os.path.realpath(data_root)
    if not os.path.isdir(root):
        raise RootfsError("X5M data partition is not mounted")
    target = os.path.join(root, f"linuxrootfs{slot}")
    stage = os.path.join(root, f".linuxrootfs{slot}.hds-staging")
    if os.path.islink(target) or os.path.islink(stage):
        raise RootfsError("refusing a symlinked slot path")
    if os.path.exists(stage):
        marker = os.path.join(stage, STAGE_MARKER)
        if not os.path.isfile(marker):
            raise RootfsError("staging path exists without our marker; left untouched")
        shutil.rmtree(stage)
    if os.path.exists(target):
        if not os.path.isdir(target) or os.listdir(target):
            raise RootfsError("target slot is not empty; left untouched")
    else:
        os.mkdir(target)

    stat = os.statvfs(root)
    free = stat.f_bavail * stat.f_frsize
    reserve = max(128 * 1024 * 1024, info["expanded_size"] // 5)
    if free < info["expanded_size"] + reserve:
        raise RootfsError("not enough free space to stage the rootfs safely")

    os.mkdir(stage)
    with open(os.path.join(stage, STAGE_MARKER), "w", encoding="ascii") as stream:
        stream.write("format=1\n")
        stream.flush()
        os.fsync(stream.fileno())
    try:
        subprocess.run(["tar", "--numeric-owner", "--same-owner", "-xpf", archive, "-C", stage], check=True)
        init = os.path.join(stage, "sbin", "init")
        model = os.path.join(stage, MODEL_MARKER)
        modules = os.path.join(stage, "lib", "modules", kernel_release)
        if not os.path.lexists(init) or not os.access(init, os.X_OK) or not os.path.isfile(model) or not os.path.isdir(modules):
            raise RootfsError("extracted rootfs failed its executable init, model or kernel-module checks")
        with open(model, encoding="utf-8", errors="replace") as stream:
            if not re.search(rf"(?m)^machine={re.escape(machine)}\s*$", stream.read(64 * 1024)):
                raise RootfsError(f"extracted rootfs is not for {machine}")
        os.sync()
        if os.path.exists(target):
            os.rmdir(target)
        os.replace(stage, target)
        os.unlink(os.path.join(target, STAGE_MARKER))
        directory = os.open(root, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        log(f"rootfs: staged verified {machine} system in linuxrootfs{slot}")
        return info
    except Exception:
        if os.path.isdir(stage) and not os.path.islink(stage):
            shutil.rmtree(stage, ignore_errors=True)
        raise
