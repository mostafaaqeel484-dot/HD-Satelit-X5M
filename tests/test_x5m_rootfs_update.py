import hashlib
import io
import os
import tarfile
import tempfile
import unittest

from boot.amlx5m.lib.amlx5m import rootfs_update


class RootfsUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name
        self.archive = os.path.join(self.root, "rootfs.tar")
        self.make_archive()

    def tearDown(self):
        self.temp.cleanup()

    def make_archive(self, machine="hdsx5m", extra=None):
        with tarfile.open(self.archive, "w") as tar:
            entries = {
                "sbin/init": (tarfile.REGTYPE, b"#!/bin/sh\n"),
                "etc/hdsatelit-model": (tarfile.REGTYPE, f"machine={machine}\n".encode()),
                "lib/modules/5.15.196/modules.dep": (tarfile.REGTYPE, b""),
            }
            entries.update(extra or {})
            for name, (kind, data) in entries.items():
                info = tarfile.TarInfo(name)
                info.type = kind
                if name == "sbin/init":
                    info.mode = 0o755
                if kind == tarfile.REGTYPE:
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
                else:
                    info.linkname = data.decode() if isinstance(data, bytes) else data
                    tar.addfile(info)

    def expected(self):
        with open(self.archive, "rb") as stream:
            data = stream.read()
        return hashlib.sha256(data).hexdigest(), len(data)

    def test_installs_only_into_inactive_empty_slot(self):
        digest, size = self.expected()
        info = rootfs_update.install_archive(
            self.archive, self.root, 2, 1, 1, digest, size, "5.15.196",
            log=lambda *_: None,
        )
        self.assertEqual(info["sha256"], digest)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "linuxrootfs2", "sbin", "init")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".linuxrootfs2.hds-staging")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "linuxrootfs2", rootfs_update.STAGE_MARKER)))

    def test_refuses_active_or_good_slot(self):
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.install_archive(self.archive, self.root, 1, 1, 1, digest, size, "5.15.196")

    def test_refuses_nonempty_target_without_deleting_it(self):
        target = os.path.join(self.root, "linuxrootfs2")
        os.mkdir(target)
        keep = os.path.join(target, "keep")
        with open(keep, "w") as stream:
            stream.write("safe")
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.install_archive(self.archive, self.root, 2, 1, 1, digest, size, "5.15.196")
        with open(keep) as stream:
            self.assertEqual(stream.read(), "safe")

    def test_replaces_only_an_older_inactive_non_good_slot(self):
        target = os.path.join(self.root, "linuxrootfs2")
        os.mkdir(target)
        with open(os.path.join(target, "old-system"), "w") as stream:
            stream.write("old")
        digest, size = self.expected()
        rootfs_update.install_archive(
            self.archive, self.root, 2, 1, 1, digest, size, "5.15.196",
            log=lambda *_: None, replace=True, pending_slot=4,
        )
        self.assertTrue(os.path.isfile(os.path.join(target, "sbin", "init")))
        self.assertFalse(os.path.exists(os.path.join(target, "old-system")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".linuxrootfs2.hds-previous")))

    def test_refuses_to_replace_pending_slot(self):
        target = os.path.join(self.root, "linuxrootfs2")
        os.mkdir(target)
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.install_archive(
                self.archive, self.root, 2, 1, 1, digest, size, "5.15.196",
                replace=True, pending_slot=2,
            )
        self.assertEqual(os.listdir(target), [])

    def test_refuses_wrong_digest(self):
        _, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.install_archive(self.archive, self.root, 2, 1, 1, "0" * 64, size, "5.15.196")

    def test_refuses_wrong_machine_and_kernel_abi(self):
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.inspect_archive(self.archive, digest, size, "5.15.197")
        self.make_archive(machine="otherbox")
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.inspect_archive(self.archive, digest, size, "5.15.196")

    def test_refuses_path_traversal(self):
        self.make_archive(extra={"../escape": (tarfile.REGTYPE, b"bad")})
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.inspect_archive(self.archive, digest, size, "5.15.196")

    def test_refuses_symlink_escape(self):
        self.make_archive(extra={"etc/escape": (tarfile.SYMTYPE, "../../outside")})
        digest, size = self.expected()
        with self.assertRaises(rootfs_update.RootfsError):
            rootfs_update.inspect_archive(self.archive, digest, size, "5.15.196")


if __name__ == "__main__":
    unittest.main()
