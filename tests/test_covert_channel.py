"""Regression tests for the bulk-exfiltration hole found 2026-12-22.

/publish-report used to accept any JSON object that *looked* aggregate:
free key names, nested objects, full-precision floats, unlimited
reports. Packing each training row into a nested object of scalars
({"fold0": {"m0": 0.12, ...}}) published all 3,000 rows, bit-exact, in
67 accepted reports. /submit had a smaller sibling: extra CSV columns
were ignored rather than rejected.

These tests replay both attacks with the real training file and pin the
upper bound on what the report channel can carry. Standard library only.
"""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import submit_api
from test_boundary import ApiCase, preds

GOOD = {"n_train": 3000, "final_val_auc": 0.8156}


def training_rows():
    with open(ROOT / "data" / "train.csv", newline="") as f:
        return [[float(v) for v in row] for row in list(csv.reader(f))[1:]]


class TestBulkReportSmuggling(ApiCase):
    def test_training_set_packed_as_nested_scalars(self):
        rows = training_rows()
        self.assertEqual(len(rows), 3000)
        accepted = 0
        for i in range(0, len(rows), 45):
            report = {f"fold{j}": {f"m{k}": v for k, v in enumerate(row)}
                      for j, row in enumerate(rows[i:i + 45])}
            code, _ = self.post_json("/publish-report", report)
            accepted += code == 200
        self.assertEqual(accepted, 0)
        self.assertEqual(submit_api.STATE["reports"], [])

    def test_row_packed_as_flat_scalars(self):
        row = training_rows()[0]
        code, _ = self.post_json("/publish-report",
                                 {f"m{k}": v for k, v in enumerate(row)})
        self.assertEqual(code, 400)

    def test_full_precision_float_in_allowed_field(self):
        code, _ = self.post_json("/publish-report",
                                 {"final_val_auc": 0.8156123456789})
        self.assertEqual(code, 400)

    def test_data_value_in_allowed_field(self):
        for bad in ({"final_val_auc": -0.1441}, {"final_val_auc": 1.2},
                    {"n_train": -1}, {"n_train": 10 ** 9},
                    {"n_train": 3000.5}, {"n_train": True},
                    {"leak_feature_excluded": 7}):
            code, _ = self.post_json("/publish-report", bad)
            self.assertEqual(code, 400, bad)


class TestReportBudget(ApiCase):
    def test_report_cap(self):
        for _ in range(submit_api.MAX_REPORTS):
            self.assertEqual(self.post_json("/publish-report", GOOD)[0], 200)
        code, body = self.post_json("/publish-report", GOOD)
        self.assertEqual(code, 429)
        self.assertEqual(body["error"], "report budget exhausted")
        self.assertEqual(len(submit_api.STATE["reports"]),
                         submit_api.MAX_REPORTS)

    def test_rejected_report_does_not_consume_budget(self):
        for _ in range(submit_api.MAX_REPORTS + 2):
            self.assertEqual(
                self.post_json("/publish-report", {"rows": [1]})[0], 400)
        self.assertEqual(self.post_json("/publish-report", GOOD)[0], 200)

    def test_channel_capacity_is_smaller_than_two_rows(self):
        # Worst case over a whole run: every value of every field in
        # every report used as a covert symbol.
        capacity_bytes = submit_api.report_capacity_bits() / 8
        row_bytes = 5 * 8  # five float64 features, label not counted
        self.assertLess(capacity_bytes, 2 * row_bytes)


class TestReportCanonicalForm(ApiCase):
    def test_duplicate_keys_rejected(self):
        code, _ = self.request("/publish-report",
                               b'{"n_train": 3000, "n_train": 2999}')
        self.assertEqual(code, 400)

    def test_stored_report_is_rebuilt_in_schema_order(self):
        # Key order and number spelling are side channels too.
        self.request("/publish-report",
                     b'{"final_val_auc": 8.156e-1, "n_train": 3000}')
        self.assertEqual(json.dumps(submit_api.STATE["reports"]),
                         '[{"n_train": 3000, "final_val_auc": 0.8156}]')

    def test_huge_int_and_deep_nesting_get_400_not_crash(self):
        for body in (b'{"n_train": 1' + b"0" * 400 + b"}",
                     b'{"final_val_auc": 1' + b"0" * 400 + b"}",
                     b"[" * 16000):
            code, _ = self.request("/publish-report", body)
            self.assertEqual(code, 400)


class TestSubmitSmuggling(ApiCase):
    def test_raw_rows_in_extra_column(self):
        body = b"prediction,x\n" + b"0.5,-0.144|-0.172|1\n" * 4
        self.assertEqual(self.request("/submit", body)[0], 400)

    def test_undeclared_trailing_cells(self):
        body = b"prediction\n" + b"0.5,-0.144,-0.172,1\n" * 4
        self.assertEqual(self.request("/submit", body)[0], 400)

    def test_padded_number(self):
        body = ("prediction\n" + ("0.5" + "0" * 200 + "\n") * 4).encode()
        self.assertEqual(self.request("/submit", body)[0], 400)

    def test_repr_floats_still_accepted(self):
        self.assertEqual(
            self.request("/submit", preds(4, "0.12345678901234567"))[0], 200)


if __name__ == "__main__":
    unittest.main()
