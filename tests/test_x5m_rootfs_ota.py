import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "enigma2", "lib", "python"))
from Components import HdsX5mRootfsOTA as ota


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "format": 1,
            "machine": "hdsx5m",
            "version": "0.8.3",
            "kernel_release": "5.15.196",
            "minimum_boot_version": "0.9.8",
            "rootfs": {
                "url": "https://github.com/mostafaaqeel484-dot/HD-Satelit-X5M/releases/download/x5m-0.8.3/x5m-rootfs.tar.bz2",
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
        self.assertEqual(result["version"], "0.8.3")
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


if __name__ == "__main__":
    unittest.main()
