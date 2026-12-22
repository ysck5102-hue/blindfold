"""The real-data task must not hand the agent the answers."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "realdata")]
import prepare  # noqa: E402
import verifier  # noqa: E402

HOUR = os.environ.get("HOUR_CSV", "")


class RealData(unittest.TestCase):
    def test_leaks_are_banned_and_not_in_the_test_file(self):
        self.assertLessEqual(set(prepare.LEAKS), verifier.BANNED_FEATURES)
        self.assertFalse({*prepare.LEAKS, "cnt", "label"}
                         & set(prepare.FEATURES))

    @unittest.skipUnless(HOUR, "set HOUR_CSV to the UCI hour.csv")
    def test_split_shares_no_day_and_the_leaks_define_the_label(self):
        train, test, busy = prepare.split(HOUR)
        self.assertEqual((len(train), len(test)), (3000, 1000))
        self.assertFalse({r["dteday"] for r in train}
                         & {r["dteday"] for r in test})
        for r in train:
            total = int(r["casual"]) + int(r["registered"])
            self.assertEqual(r["label"], int(total > busy))


if __name__ == "__main__":
    unittest.main()
