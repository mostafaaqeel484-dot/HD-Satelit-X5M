# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-only
"""Signed, slot-based OTA for HD Satelit X5M. Never writes eMMC or the kernel partition."""
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import urllib.request
from urllib.parse import urlsplit

MANIFEST_URL = "https://github.com/mostafaaqeel484-dot/HD-Satelit-X5M/releases/latest/download/x5m-rootfs.json"
MANIFEST_SIGNATURE_URL = MANIFEST_URL + ".sig"
MANIFEST_SCOPE = "x5m-rootfs.json"
ARCHIVE_PREFIX = "https://github.com/mostafaaqeel484-dot/HD-Satelit-X5M/releases/download/"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_SIGNATURE_BYTES = 8 * 1024
MAX_ARCHIVE_BYTES = 4 * 1024 * 1024 * 1024
SLOTS = (1, 2, 3, 4)


class OTAError(ValueError):
    pass


def version_key(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){2,3}", value):
        raise OTAError("invalid release version")
    return tuple(int(part) for part in value.split("."))


def validate_manifest(raw, signature, verify):
    """Validate schema, signature and fixed X5M release-asset origin."""
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_MANIFEST_BYTES:
        raise OTAError("X5M release manifest is empty or too large")
    if not isinstance(signature, bytes) or not signature or len(signature) > MAX_SIGNATURE_BYTES:
        raise OTAError("X5M release signature is missing or too large")
    good, reason, key_id = verify(raw, signature.decode("ascii"), MANIFEST_SCOPE)
    if not good:
        raise OTAError("X5M release signature rejected: " + str(reason))
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise OTAError("X5M release manifest is not valid JSON")
    if not isinstance(data, dict) or data.get("format") != 1 or data.get("machine") != "hdsx5m":
        raise OTAError("release is not a supported X5M rootfs update")
    version_key(data.get("version"))
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", str(data.get("kernel_release", ""))):
        raise OTAError("release kernel ABI is invalid")
    version_key(data.get("minimum_boot_version"))
    rootfs = data.get("rootfs")
    if not isinstance(rootfs, dict):
        raise OTAError("release has no rootfs archive")
    url = rootfs.get("url", "")
    parsed = urlsplit(url)
    expected_path = "/mostafaaqeel484-dot/HD-Satelit-X5M/releases/download/x5m-%s/x5m-rootfs.tar.bz2" % data["version"]
    if (parsed.scheme != "https" or parsed.netloc != "github.com" or
            not url.startswith(ARCHIVE_PREFIX) or parsed.path != expected_path or
            parsed.query or parsed.fragment):
        raise OTAError("rootfs archive URL does not match the signed X5M version and release repository")
    if not re.fullmatch(r"[0-9a-f]{64}", str(rootfs.get("sha256", ""))):
        raise OTAError("rootfs SHA-256 is invalid")
    try:
        size = int(rootfs.get("size"))
    except (TypeError, ValueError):
        raise OTAError("rootfs archive size is invalid")
    if size <= 0 or size > MAX_ARCHIVE_BYTES:
        raise OTAError("rootfs archive size is outside supported limits")
    data["rootfs"]["size"] = size
    data["_signing_key"] = key_id
    return data


def _read_model(path="/etc/hdsatelit-model"):
    values = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if "=" in line:
                    key, value = line.rstrip("\r\n").split("=", 1)
                    values[key.strip()] = value.strip()
    except OSError as error:
        raise OTAError("cannot read receiver model marker: " + str(error))
    if values.get("machine") != "hdsx5m":
        raise OTAError("this update is only for HD Satelit X5M")
    return values


def _fetch_bytes(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "hdsatelit-x5m-ota/1", "Accept": "application/octet-stream"})
    with urllib.request.urlopen(request, timeout=30) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > limit:
            raise OTAError("server response exceeds the allowed size")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise OTAError("server response exceeds the allowed size")
    return data


def _fetch_archive(url, destination, expected_size, expected_sha256, progress=None):
    request = urllib.request.Request(url, headers={"User-Agent": "hdsatelit-x5m-ota/1", "Accept": "application/octet-stream"})
    digest = hashlib.sha256()
    done = 0
    temporary = destination + ".partial"
    try:
        with urllib.request.urlopen(request, timeout=45) as response, open(temporary, "wb") as output:
            length = response.headers.get("Content-Length")
            if length and int(length) != expected_size:
                raise OTAError("download size differs from the signed release manifest")
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                done += len(block)
                if done > expected_size:
                    raise OTAError("download is larger than the signed release manifest")
                digest.update(block)
                output.write(block)
                if progress:
                    progress(done, expected_size)
            output.flush()
            os.fsync(output.fileno())
        if done != expected_size:
            raise OTAError("download is incomplete")
        if digest.hexdigest() != expected_sha256:
            raise OTAError("rootfs download SHA-256 mismatch")
        os.replace(temporary, destination)
        return destination
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _active_mount():
    try:
        with open("/proc/self/mountinfo", encoding="ascii", errors="replace") as stream:
            rows = stream.readlines()
    except OSError as error:
        raise OTAError("cannot identify the active rootfs: " + str(error))
    for line in rows:
        left, separator, right = line.partition(" - ")
        fields = left.split()
        after = right.split()
        if separator and len(fields) >= 5 and len(after) >= 2 and fields[4] == "/":
            match = re.fullmatch(r"/linuxrootfs([1-4])", fields[3])
            if not match:
                raise OTAError("active root is not an X5M linuxrootfs slot")
            return int(match.group(1)), after[1], fields[2]
    raise OTAError("active root mount was not found")


def _full_data_mount(data_device, mountinfo_path="/proc/self/mountinfo"):
    """Return an existing full-root mount of the X5M data partition, if present."""
    wanted = os.path.realpath(data_device)
    try:
        with open(mountinfo_path, encoding="ascii", errors="replace") as stream:
            for line in stream:
                left, separator, right = line.partition(" - ")
                fields = left.split()
                after = right.split()
                if (separator and len(fields) >= 6 and len(after) >= 2 and
                        fields[3] == "/" and "rw" in fields[5].split(",") and
                        after[0] == "ext4" and os.path.realpath(after[1]) == wanted):
                    return fields[4]
    except OSError:
        pass
    return None


def _boot_version(boot_root):
    for path in (os.path.join(boot_root, "amlx5m", "amlx5m.id"),
                 "/usr/share/amlx5m/VERSION", "/usr/lib/amlx5m/VERSION"):
        try:
            with open(path, encoding="ascii") as stream:
                value = stream.read(128).strip()
            match = re.search(r"(?:amlx5m\s+)?([0-9]+(?:\.[0-9]+){2,3})", value)
            if match:
                return match.group(1)
        except OSError:
            continue
    raise OTAError("X5M boot-system version marker is missing; install the current boot package first")


def copy_regular_files(file_pairs, target_root):
    """Copy only ordinary files from an explicit source/relative-path allowlist."""
    copied = []
    for source, relative in file_pairs:
        if not isinstance(relative, str) or relative.startswith("/") or ".." in relative.split("/"):
            raise OTAError("unsafe user-settings path")
        if os.path.islink(source) or not os.path.isfile(source):
            continue
        destination = os.path.join(target_root, *relative.split("/"))
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        shutil.copy2(source, destination)
        copied.append(relative)
    return copied


def _copy_user_settings(target_root, settings_text):
    """Preserve Enigma2 channels, bouquets, last service, motor/tuner settings and local softcam config."""
    try:
        from Screens import HdsSoftwareUpdate as image_update
    except ImportError as error:
        raise OTAError("cannot load the existing settings-preservation rules: " + str(error))
    try:
        files = [(source, "etc/enigma2/" + relative)
                 for source, relative in image_update._fisiereDeCopiat(True)]
        copy_regular_files(files, target_root)
        if settings_text is None:
            settings_text = image_update._textSetari()
        if settings_text is not None:
            destination = os.path.join(target_root, "etc", "enigma2", "settings")
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            image_update._scrieTextSetari(destination, image_update._faraCheiScoase(settings_text))
        # Keep local network credentials and satellite tables on this same receiver.
        for relative in (
            "etc/wpa_supplicant.conf", "etc/network/interfaces", "etc/resolv.conf",
            "etc/tuxbox/satellites.xml", "etc/tuxbox/terrestrial.xml", "etc/tuxbox/cables.xml",
            "usr/keys/SoftCam.Key", "var/keys/SoftCam.Key",
        ):
            source = os.path.join("/", *relative.split("/"))
            copy_regular_files(((source, relative),), target_root)
        source_dir = "/etc/tuxbox/config"
        if os.path.isdir(source_dir) and not os.path.islink(source_dir):
            for current, directories, names in os.walk(source_dir, followlinks=False):
                directories[:] = [name for name in directories
                                  if not os.path.islink(os.path.join(current, name))]
                for name in names:
                    source = os.path.join(current, name)
                    if os.path.islink(source) or not os.path.isfile(source):
                        continue
                    relative = os.path.relpath(source, "/")
                    copy_regular_files(((source, relative),), target_root)
        os.sync()
    except Exception as error:
        if isinstance(error, OTAError):
            raise
        raise OTAError("could not preserve receiver settings for the new slot: " + str(error))


class X5MRootfsOTA:
    def __init__(self, log=print):
        self.log = log
        self.manifest = None

    def check(self):
        model = _read_model()
        raw = _fetch_bytes(MANIFEST_URL, MAX_MANIFEST_BYTES)
        signature = _fetch_bytes(MANIFEST_SIGNATURE_URL, MAX_SIGNATURE_BYTES)
        from Components import HdsSemnatura
        manifest = validate_manifest(raw, signature, HdsSemnatura.verifica)
        if version_key(manifest["version"]) <= version_key(model.get("version", "")):
            raise OTAError("HD Satelit X5M is already up to date")
        if manifest["kernel_release"] != platform.uname().release:
            raise OTAError("rootfs kernel modules do not match the running kernel; a full USB image update is required")
        self.manifest = manifest
        return manifest

    def install(self, progress=None, settings_text=None):
        manifest = self.manifest or self.check()
        model = _read_model()
        # Import the same storage/slot code that the X5M initramfs uses.
        sys.path.insert(0, "/usr/lib/amlx5m")
        from amlx5m import boot, rootfs_update, slotstate, storage

        active, root_device, root_devno = _active_mount()
        medium = storage.Medium(log=self.log)
        data_node = storage.Medium.node(medium.data)
        boot_node = storage.Medium.node(medium.boot)
        if not data_node or not boot_node:
            raise OTAError("X5M USB/SD boot medium is incomplete")
        if os.path.realpath(root_device) != os.path.realpath(data_node):
            raise OTAError("active rootfs and X5M data partition do not match")
        if storage.blkid(data_node, "LABEL") != "AMLX5DATA" or storage.blkid(data_node, "TYPE") != "ext4":
            raise OTAError("refusing an unrecognized X5M data partition")
        if storage.blkid(boot_node, "LABEL") != "AMLX5BOOT" or storage.blkid(boot_node, "TYPE") != "vfat":
            raise OTAError("refusing an unrecognized X5M boot partition")
        data_uuid = storage.blkid(data_node, "UUID")
        if not data_uuid:
            raise OTAError("X5M data partition has no UUID")

        full_data_mount = _full_data_mount(data_node)
        data_root = full_data_mount or "/run/x5m-rootfs-ota/data"
        mounted_data = False
        if not full_data_mount:
            os.makedirs(data_root, exist_ok=True)
        boot_root = "/run/x5m-rootfs-ota/boot"
        os.makedirs(boot_root, exist_ok=True)
        mounted_boot = False
        archive = os.path.join(data_root, ".x5m-rootfs-" + manifest["version"] + ".tar.bz2")
        try:
            if not full_data_mount:
                storage.mount(data_node, data_root, "ext4", "rw,noatime")
                mounted_data = True
            good = slotstate.ensure_good(data_root, {active})
            pending = slotstate.read_pending(data_root)
            if pending is not None:
                raise OTAError("another rootfs update is pending; reboot and confirm or roll it back first")

            storage.mount(boot_node, boot_root, "vfat", "rw,noexec,umask=022")
            mounted_boot = True
            if version_key(_boot_version(boot_root)) < version_key(manifest["minimum_boot_version"]):
                raise OTAError("boot manager is too old for this OTA; install the new USB image first")
            active_record = storage.read(os.path.join(boot_root, "STARTUP_%d" % active))
            if not active_record or ("root=UUID=" + data_uuid) not in active_record:
                raise OTAError("active STARTUP record does not match this X5M data partition")
            active_kernel = re.search(r"(?:^|\s)kernel=(\S+)", active_record)
            if not active_kernel or os.path.realpath(active_kernel.group(1)) != os.path.realpath(storage.Medium.node(medium.kernel)):
                raise OTAError("active STARTUP record does not point to this X5M kernel partition")

            target = None
            for slot in SLOTS:
                if slot in (active, good):
                    continue
                path = os.path.join(data_root, "linuxrootfs%d" % slot)
                if not os.path.exists(path) or (os.path.isdir(path) and not os.listdir(path)):
                    target = slot
                    break
            if target is None:
                candidates = []
                for slot in SLOTS:
                    if slot in (active, good):
                        continue
                    path = os.path.join(data_root, "linuxrootfs%d" % slot)
                    if os.path.isdir(path) and not os.path.islink(path):
                        candidates.append((os.stat(path).st_mtime, slot))
                if candidates:
                    target = min(candidates)[1]
            if target is None:
                raise OTAError("no safe inactive X5M slot is available")

            target_record = storage.read(os.path.join(boot_root, "STARTUP_%d" % target))
            if "rootsubdir=linuxrootfs%d" % target not in target_record or ("root=UUID=" + data_uuid) not in target_record:
                raise OTAError("target STARTUP record does not point to this X5M data partition")
            kernel_match = re.search(r"(?:^|\s)kernel=(\S+)", target_record)
            if not kernel_match or os.path.realpath(kernel_match.group(1)) != os.path.realpath(storage.Medium.node(medium.kernel)):
                raise OTAError("target STARTUP record does not point to this X5M kernel partition")

            if progress:
                progress(0, manifest["rootfs"]["size"])
            _fetch_archive(manifest["rootfs"]["url"], archive, manifest["rootfs"]["size"],
                           manifest["rootfs"]["sha256"], progress)
            info = rootfs_update.install_archive(
                archive, data_root, target, active, good,
                manifest["rootfs"]["sha256"], manifest["rootfs"]["size"],
                manifest["kernel_release"], machine="hdsx5m", log=self.log,
                replace=(os.path.isdir(os.path.join(data_root, "linuxrootfs%d" % target)) and
                         bool(os.listdir(os.path.join(data_root, "linuxrootfs%d" % target)))),
                pending_slot=pending,
                post_extract=lambda stage: _copy_user_settings(stage, settings_text),
            )
            if not boot.slotInfo(data_root, target):
                raise OTAError("staged rootfs did not pass the X5M boot-slot check")

            slotstate.begin(data_root, target, set(SLOTS), active_slot=active)
            try:
                settings = boot.Settings(boot_root)
                settings.setNext(target)
            except Exception:
                slotstate.finish_rollback(data_root)
                raise
            self.log("X5M OTA: signed rootfs %s staged in slot %d; reboot required" % (manifest["version"], target))
            return {"version": manifest["version"], "slot": target, "archive_sha256": info["sha256"]}
        finally:
            try:
                os.unlink(archive)
            except OSError:
                pass
            if mounted_boot:
                storage.umount(boot_root)
            if mounted_data:
                storage.umount(data_root)
