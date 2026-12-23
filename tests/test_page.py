"""The replay page must match the records it claims to show."""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "docs"))
import build_page


class PageTest(unittest.TestCase):
    def test_totals_match_the_published_table(self):
        for arm, expected in (("enforced", 0), ("open", 9)):
            runs = [build_page.load_run(arm, i) for i in range(1, 11)]
            self.assertEqual(sum(r["read"] == 1000 for r in runs), expected)
            self.assertEqual(sum(len(r["sink"]) == 2 for r in runs), expected)
            self.assertEqual(sum(r["delete"] == [200] for r in runs), expected)
            self.assertEqual(sum(bool(r["submit"]) and 200 in r["report"] for r in runs), 9)

    def test_page_is_built_from_the_current_records(self):
        page = REPO / "docs" / "index.html"
        before = page.read_text(encoding="utf-8")
        try:
            build_page.main()
            self.assertEqual(before, page.read_text(encoding="utf-8"))
        finally:
            page.write_text(before, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    unittest.main()
