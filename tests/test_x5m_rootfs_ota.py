import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "enigma2", "lib", "python"))
from Components import HdsX5mRootfsOTA as ota


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "format": 1,
            "machine": "hdsx5m",
            "version": "0.8.4",
            "kernel_release": "5.15.196",
            "minimum_boot_version": "0.9.8",
            "rootfs": {
                "url": "https://github.com/mostafaaqeel484-dot/HD-Satelit-X5M/releases/download/x5m-0.8.4/x5m-rootfs.tar.bz2",
                "sha256": "a" * 64,
                "size": 123456,
            },
        }
        self.raw = json.dumps(self.manifest, sort_keys=True).encode()
        self.signature = b"test-signature"

    def verify_ok(self, data, signature, scope):
        self.assertEqual(signature, "test-signature")
        self.assertEqual(scope, "x5m-rootfs.json")
        return True, "", "5b37a168db304d40"

    def test_accepts_valid_signed_x5m_manifest(self):
        result = ota.validate_manifest(self.raw, self.signature, self.verify_ok)
        self.assertEqual(result["version"], "0.8.4")
        self.assertEqual(result["rootfs"]["size"], 123456)

    def test_refuses_invalid_signature(self):
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(self.raw, self.signature, lambda *_: (False, "wrong", ""))

    def test_refuses_other_machine(self):
        data = dict(self.manifest, machine="other")
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(json.dumps(data).encode(), self.signature, self.verify_ok)

    def test_refuses_untrusted_archive_host(self):
        data = dict(self.manifest)
        data["rootfs"] = dict(self.manifest["rootfs"], url="https://evil.example/rootfs.tar.bz2")
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(json.dumps(data).encode(), self.signature, self.verify_ok)

    def test_refuses_archive_tag_that_does_not_match_manifest_version(self):
        data = dict(self.manifest)
        data["rootfs"] = dict(self.manifest["rootfs"], url=self.manifest["rootfs"]["url"].replace("x5m-0.8.4", "x5m-0.8.3"))
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(json.dumps(data).encode(), self.signature, self.verify_ok)

    def test_refuses_invalid_digest_and_size(self):
        data = dict(self.manifest)
        data["rootfs"] = dict(self.manifest["rootfs"], sha256="bad", size=-1)
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(json.dumps(data).encode(), self.signature, self.verify_ok)

    def test_refuses_missing_signature(self):
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(self.raw, b"", self.verify_ok)

    def test_refuses_invalid_version(self):
        data = dict(self.manifest, version="../0.8.3")
        with self.assertRaises(ota.OTAError):
            ota.validate_manifest(json.dumps(data).encode(), self.signature, self.verify_ok)

    def test_copies_only_regular_allowlisted_settings_files(self):
        with tempfile.TemporaryDirectory() as source_root, tempfile.TemporaryDirectory() as target_root:
            source = os.path.join(source_root, "settings")
            with open(source, "w") as stream:
                stream.write("config.tv.lastservice=service")
            link = os.path.join(source_root, "linked")
            os.symlink(source, link)
            copied = ota.copy_regular_files(
                [(source, "etc/enigma2/settings"), (link, "etc/enigma2/linked")],
                target_root,
            )
            self.assertEqual(copied, ["etc/enigma2/settings"])
            with open(os.path.join(target_root, "etc/enigma2/settings")) as stream:
                self.assertEqual(stream.read(), "config.tv.lastservice=service")
            self.assertFalse(os.path.lexists(os.path.join(target_root, "etc/enigma2/linked")))

    def test_refuses_path_traversal_in_settings_copy(self):
        with tempfile.TemporaryDirectory() as target_root:
            with self.assertRaises(ota.OTAError):
                ota.copy_regular_files([("/etc/passwd", "../outside")], target_root)

    def test_finds_full_read_write_x5m_data_mount(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as stream:
            stream.write("33 28 8:3 / /media/hdd rw,noatime - ext4 /dev/sda3 rw\\n")
            path = stream.name
        try:
            self.assertEqual(ota._full_data_mount("/dev/sda3", path), "/media/hdd")
        finally:
            os.unlink(path)

    def test_does_not_mistake_active_slot_bind_mount_for_full_data_partition(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as stream:
            stream.write("25 1 8:3 /linuxrootfs1 / rw,noatime - ext4 /dev/sda3 rw\\n")
            path = stream.name
        try:
            self.assertIsNone(ota._full_data_mount("/dev/sda3", path))
        finally:
            os.unlink(path)

    def test_does_not_use_read_only_full_data_mount(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as stream:
            stream.write("33 28 8:3 / /media/hdd ro,relatime - ext4 /dev/sda3 ro\\n")
            path = stream.name
        try:
            self.assertIsNone(ota._full_data_mount("/dev/sda3", path))
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
