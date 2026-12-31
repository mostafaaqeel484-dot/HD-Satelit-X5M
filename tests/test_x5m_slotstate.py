import os
import tempfile
import unittest

from boot.amlx5m.lib.amlx5m import slotstate


class SlotStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name
        os.makedirs(os.path.join(self.root, "amlx5m"))

    def tearDown(self):
        self.temp.cleanup()

    def put(self, name, value):
        with open(os.path.join(self.root, "amlx5m", name), "w") as stream:
            stream.write(str(value) + "\n")

    def test_first_use_marks_slot_one_good(self):
        self.assertEqual(slotstate.ensure_good(self.root, {1}), 1)
        self.assertEqual(slotstate.read_good(self.root), 1)

    def test_existing_good_slot_is_preserved(self):
        self.put("good-slot", 2)
        self.assertEqual(slotstate.ensure_good(self.root, {1, 2}), 2)

    def test_begin_rejects_good_or_missing_slot(self):
        self.put("good-slot", 1)
        with self.assertRaises(ValueError):
            slotstate.begin(self.root, 1, {1, 2})
        with self.assertRaises(ValueError):
            slotstate.begin(self.root, 3, {1, 2})

    def test_begin_refuses_active_slot_and_existing_pending_update(self):
        self.put("good-slot", 1)
        with self.assertRaises(ValueError):
            slotstate.begin(self.root, 2, {1, 2}, active_slot=2)
        slotstate.begin(self.root, 2, {1, 2}, active_slot=1)
        with self.assertRaises(ValueError):
            slotstate.begin(self.root, 3, {1, 2, 3}, active_slot=1)

    def test_three_failed_starts_roll_back_to_good_slot(self):
        self.put("good-slot", 1)
        slotstate.begin(self.root, 2, {1, 2})
        self.put("tries", 3)
        self.assertEqual(slotstate.rollback_target(self.root, {1, 2}, 3), 1)
        # The caller first writes STARTUP to the fallback, then commits this state.
        self.assertEqual(slotstate.read_pending(self.root), 2)
        slotstate.finish_rollback(self.root)
        self.assertIsNone(slotstate.read_pending(self.root))
        self.assertEqual(slotstate._read(os.path.join(self.root, "amlx5m", "tries")), "0")

    def test_no_rollback_before_threshold_or_without_pending(self):
        self.put("good-slot", 1)
        self.assertIsNone(slotstate.rollback_target(self.root, {1}, 2))
        self.assertIsNone(slotstate.rollback_target(self.root, {1}, 3))

    def test_confirm_clears_pending_and_attempts(self):
        self.put("good-slot", 1)
        slotstate.begin(self.root, 2, {1, 2})
        self.put("tries", 2)
        self.assertTrue(slotstate.confirm(self.root, 2))
        self.assertEqual(slotstate.read_good(self.root), 2)
        self.assertIsNone(slotstate.read_pending(self.root))
        self.assertEqual(slotstate._read(os.path.join(self.root, "amlx5m", "tries")), "0")


if __name__ == "__main__":
    unittest.main()
