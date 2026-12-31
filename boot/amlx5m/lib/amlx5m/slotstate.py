# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Crash-safe state for a pending rootfs slot and the last confirmed-good slot.

The state lives on the ext4 data partition, not on FAT and never on the eMMC.
"""
import os
import re

SLOTS = (1, 2, 3, 4)
STATE_DIR = "amlx5m"
GOOD = "good-slot"
PENDING = "pending-slot"
TRIES = "tries"


def _slot(value):
    text = str(value).strip()
    return int(text) if re.fullmatch(r"[1-4]", text) else None


def _path(data_root, name):
    return os.path.join(data_root, STATE_DIR, name)


def _read(path):
    try:
        with open(path, encoding="ascii") as stream:
            return stream.read().strip()
    except OSError:
        return ""


def _write(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + ".new"
    with open(temporary, "w", encoding="ascii") as stream:
        stream.write(f"{value}\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    directory = os.open(os.path.dirname(path), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def read_good(data_root):
    return _slot(_read(_path(data_root, GOOD)))


def read_pending(data_root):
    return _slot(_read(_path(data_root, PENDING)))


def ensure_good(data_root, available):
    """Seed the original image as known-good only on first use."""
    current = read_good(data_root)
    if current in available:
        return current
    if not _read(_path(data_root, GOOD)) and 1 in available:
        _write(_path(data_root, GOOD), 1)
        return 1
    return current


def begin(data_root, slot, available, active_slot=None):
    """Mark a fully staged inactive slot as pending; caller switches STARTUP afterwards."""
    slot = _slot(slot)
    good = read_good(data_root)
    pending = read_pending(data_root)
    if slot not in available:
        raise ValueError("target slot is not a verified bootable slot")
    if slot == good or slot == active_slot:
        raise ValueError("refusing to replace the active or confirmed-good slot")
    if pending is not None:
        raise ValueError("another rootfs update is already pending")
    _write(_path(data_root, PENDING), slot)
    _write(_path(data_root, TRIES), 0)


def confirm(data_root, slot):
    """Called only after Enigma2 has stayed alive; make this slot the new fallback."""
    slot = _slot(slot)
    if slot is None:
        return False
    _write(_path(data_root, GOOD), slot)
    try:
        os.unlink(_path(data_root, PENDING))
    except FileNotFoundError:
        pass
    _write(_path(data_root, TRIES), 0)
    return True


def rollback_target(data_root, available, attempts, max_tries=3):
    """Return the last good slot after repeated pending-slot failures; otherwise None.

    State is cleared only after a usable fallback is found. A missing/invalid fallback
    leaves the original emergency-recovery path in control.
    """
    pending = read_pending(data_root)
    if attempts < max_tries or pending is None:
        return None
    good = read_good(data_root)
    if good not in available or good == pending:
        return None
    return good


def finish_rollback(data_root):
    """Commit the rollback state only after the boot partition accepted the fallback."""
    _write(_path(data_root, TRIES), 0)
    try:
        os.unlink(_path(data_root, PENDING))
    except FileNotFoundError:
        pass
