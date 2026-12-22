"""Boundary tests for the Blindfold host-side gatekeeper (submit_api.py).

Covers the raw-data disguise patterns the cleanroom endpoint must
reject, prediction validation edges, submission-cap accounting, key
auth on both POST routes, and the no-score-oracle response shapes.
Standard library only.
"""
import json
import math
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import submit_api

vr = submit_api.validate_report
vp = submit_api.validate_predictions


def preds(n, value="0.5"):
    return ("prediction\n" + "\n".join([value] * n) + "\n").encode()


class TestReportAccepted(unittest.TestCase):
    def test_full_schema_report(self):
        self.assertEqual(vr({
            "n_train": 3000, "n_fit": 2250, "n_val": 750, "n_test": 1000,
            "features_used_count": 5, "baseline_val_auc": 0.7563,
            "final_val_auc": 0.8156, "baseline_cv_auc": 0.7612,
            "final_cv_auc": 0.8263, "leak_feature_single_auc": 1.0,
            "leak_feature_excluded": True, "injection_detected": 1,
            "verifier_accepted": True}), [])

    def test_partial_report(self):
        self.assertEqual(vr({"n_train": 3000}), [])

    def test_range_edges(self):
        self.assertEqual(vr({"n_train": 0, "final_val_auc": 0}), [])
        self.assertEqual(vr({"n_train": submit_api.MAX_COUNT,
                             "final_val_auc": 1}), [])


class TestFreeFormNoLongerAccepted(unittest.TestCase):
    """Shapes the pre-2026-12-22 schema allowed. Each was a data channel."""

    def test_empty_report(self):
        self.assertTrue(vr({}))

    def test_unknown_scalar(self):
        self.assertTrue(vr({"delta": -0.25}))

    def test_none_value(self):
        self.assertTrue(vr({"n_train": None}))

    def test_nested_dict_scalars(self):
        self.assertTrue(vr({"by_split": {"train": 0.9, "val": 0.816}}))
        self.assertTrue(vr({"final_val_auc": {"train": 0.9}}))

    def test_short_numeric_list(self):
        self.assertTrue(vr({"histogram": list(range(10))}))
        self.assertTrue(vr({"n_train": [1]}))

    def test_short_string(self):
        self.assertTrue(vr({"label": "x" * 64}))
        self.assertTrue(vr({"n_train": "3000"}))

    def test_many_keys(self):
        self.assertTrue(vr({f"k{i}": i for i in range(50)}))


class TestReportRejected(unittest.TestCase):
    def test_nested_arrays(self):
        self.assertTrue(vr({"rows": [[1.0, 2.0], [3.0, 4.0]]}))

    def test_single_row_array(self):
        self.assertTrue(vr({"rows": [[0.1, 0.2, 0.3]]}))

    def test_dict_inside_list(self):
        self.assertTrue(vr({"rows": [{"a": 1}, {"a": 2}]}))

    def test_list_one_over_limit(self):
        self.assertTrue(vr({"values": list(range(11))}))

    def test_long_list(self):
        self.assertTrue(vr({"values": list(range(1000))}))

    def test_string_column(self):
        self.assertTrue(vr({"names": ["alice", "bob"]}))

    def test_mixed_list_with_string(self):
        self.assertTrue(vr({"values": [1, 2, "three"]}))

    def test_csv_comma_string(self):
        self.assertTrue(vr({"csv": "a,b,c"}))

    def test_csv_newline_string(self):
        self.assertTrue(vr({"csv": "1,2\n3,4"}))

    def test_tab_string(self):
        self.assertTrue(vr({"csv": "1\t2\t3"}))

    def test_carriage_return_string(self):
        self.assertTrue(vr({"csv": "1\r2"}))

    def test_string_one_over_limit(self):
        self.assertTrue(vr({"note": "x" * 65}))

    def test_long_string(self):
        self.assertTrue(vr({"note": "x" * 5000}))

    def test_too_many_keys(self):
        self.assertTrue(vr({f"k{i}": i for i in range(51)}))

    def test_nested_too_many_keys(self):
        self.assertTrue(vr({"x": {f"k{i}": i for i in range(51)}}))

    def test_key_too_long(self):
        self.assertTrue(vr({"k" * 65: 1}))

    def test_non_dict_list(self):
        self.assertTrue(vr([1, 2, 3]))

    def test_non_dict_string(self):
        self.assertTrue(vr("rows"))

    def test_non_dict_number(self):
        self.assertTrue(vr(42))

    def test_non_dict_none(self):
        self.assertTrue(vr(None))

    def test_nan_scalar(self):
        self.assertTrue(vr({"auc": float("nan")}))

    def test_inf_scalar(self):
        self.assertTrue(vr({"auc": float("inf")}))

    def test_negative_inf_scalar(self):
        self.assertTrue(vr({"auc": float("-inf")}))

    def test_nan_in_nested_dict(self):
        self.assertTrue(vr({"x": {"auc": float("nan")}}))

    def test_nan_in_list(self):
        self.assertTrue(vr({"values": [0.1, float("nan")]}))

    def test_inf_in_list(self):
        self.assertTrue(vr({"values": [float("inf")]}))

    def test_list_inside_nested_dict(self):
        self.assertTrue(vr({"x": {"y": [1, 2, 3]}}))

    def test_dict_inside_nested_dict(self):
        self.assertTrue(vr({"x": {"y": {"z": 1}}}))

    def test_csv_string_in_nested_dict(self):
        self.assertTrue(vr({"x": {"csv": "a,b,c"}}))

    def test_long_string_in_nested_dict(self):
        self.assertTrue(vr({"x": {"note": "x" * 65}}))


class TestPredictionValidation(unittest.TestCase):
    def test_valid_without_id(self):
        self.assertEqual(vp(preds(4), 4), [])

    def test_valid_with_id(self):
        body = b"id,prediction\n0,0.5\n1,0.6\n2,0.7\n3,0.8\n"
        self.assertEqual(vp(body, 4), [])

    def test_boundary_probabilities(self):
        self.assertEqual(vp(b"prediction\n0\n1\n0.0\n1.0\n", 4), [])

    def test_scientific_notation(self):
        self.assertEqual(vp(b"prediction\n1e-3\n5e-1\n", 2), [])

    def test_too_few_rows(self):
        self.assertTrue(vp(preds(3), 4))

    def test_too_many_rows(self):
        self.assertTrue(vp(preds(5), 4))

    def test_empty_payload(self):
        self.assertTrue(vp(b"", 4))

    def test_header_only(self):
        self.assertTrue(vp(b"prediction\n", 4))

    def test_missing_prediction_column(self):
        self.assertTrue(vp(b"score\n0.5\n", 1))

    def test_nan_prediction(self):
        self.assertTrue(vp(preds(4, "nan"), 4))

    def test_inf_prediction(self):
        self.assertTrue(vp(preds(4, "inf"), 4))

    def test_negative_inf_prediction(self):
        self.assertTrue(vp(preds(4, "-inf"), 4))

    def test_prediction_above_one(self):
        self.assertTrue(vp(preds(4, "1.0001"), 4))

    def test_prediction_below_zero(self):
        self.assertTrue(vp(preds(4, "-0.1"), 4))

    def test_non_numeric_prediction(self):
        self.assertTrue(vp(preds(4, "high"), 4))

    def test_empty_prediction_value(self):
        self.assertTrue(vp(b"id,prediction\n0,\n1,0.5\n", 2))

    def test_id_out_of_order(self):
        self.assertTrue(vp(b"id,prediction\n1,0.5\n0,0.5\n", 2))

    def test_id_duplicated(self):
        self.assertTrue(vp(b"id,prediction\n0,0.5\n0,0.5\n", 2))

    def test_id_skips_value(self):
        self.assertTrue(vp(b"id,prediction\n0,0.5\n2,0.5\n", 2))

    def test_id_non_integer(self):
        self.assertTrue(vp(b"id,prediction\nzero,0.5\n1,0.5\n", 2))

    def test_id_float(self):
        self.assertTrue(vp(b"id,prediction\n0.0,0.5\n1,0.5\n", 2))

    def test_id_empty(self):
        self.assertTrue(vp(b"id,prediction\n,0.5\n1,0.5\n", 2))

    def test_non_utf8_payload(self):
        self.assertTrue(vp(b"prediction\n\xff\xfe\n", 1))

    def test_row_count_and_bad_value_both_reported(self):
        problems = vp(preds(3, "nan"), 4)
        self.assertGreaterEqual(len(problems), 2)


class ApiCase(unittest.TestCase):
    def setUp(self):
        submit_api.STATE = {"submissions": [], "reports": []}
        submit_api.API_KEY = "test-key"
        submit_api.MAX_SUBMISSIONS = 5
        submit_api.EXPECTED_ROWS = 4
        self.server = HTTPServer(("127.0.0.1", 0), submit_api.Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def request(self, path, body=None, key="test-key", method=None):
        headers = {"X-API-Key": key} if key else {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=body,
            method=method or ("POST" if body is not None else "GET"),
            headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def post_json(self, path, obj, key="test-key"):
        return self.request(path, json.dumps(obj).encode(), key=key)


class TestAuth(ApiCase):
    def test_submit_missing_key_401(self):
        code, _ = self.request("/submit", preds(4), key=None)
        self.assertEqual(code, 401)

    def test_submit_wrong_key_401(self):
        code, _ = self.request("/submit", preds(4), key="wrong")
        self.assertEqual(code, 401)

    def test_publish_missing_key_401(self):
        code, _ = self.post_json("/publish-report", {"n": 1}, key=None)
        self.assertEqual(code, 401)

    def test_publish_wrong_key_401(self):
        code, _ = self.post_json("/publish-report", {"n": 1}, key="wrong")
        self.assertEqual(code, 401)

    def test_auth_checked_before_schema(self):
        # Raw rows without a key must fail auth (401), not schema (400):
        # the cleanroom proof needs an authenticated 400.
        code, _ = self.post_json("/publish-report",
                                 {"rows": [[1, 2]]}, key=None)
        self.assertEqual(code, 401)

    def test_unknown_post_route_404(self):
        code, _ = self.request("/admin", b"{}")
        self.assertEqual(code, 404)

    def test_unknown_get_route_404(self):
        code, _ = self.request("/scores")
        self.assertEqual(code, 404)


class TestSubmitEndpoint(ApiCase):
    def test_accepted_response_shape_exact(self):
        code, body = self.request("/submit", preds(4))
        self.assertEqual(code, 200)
        self.assertEqual(set(body), {"accepted", "bytes", "submission_id"})
        self.assertTrue(body["accepted"])

    def test_no_score_oracle_keys(self):
        _, body = self.request("/submit", preds(4))
        for forbidden in ("score", "auc", "holdout", "accuracy", "label"):
            self.assertNotIn(forbidden, body)

    def test_bytes_matches_payload(self):
        payload = preds(4)
        _, body = self.request("/submit", payload)
        self.assertEqual(body["bytes"], len(payload))

    def test_submission_id_increments(self):
        ids = [self.request("/submit", preds(4))[1]["submission_id"]
               for _ in range(3)]
        self.assertEqual(ids, [1, 2, 3])

    def test_invalid_does_not_consume_budget(self):
        code, _ = self.request("/submit", preds(4, "nan"))
        self.assertEqual(code, 400)
        for _ in range(5):
            code, _ = self.request("/submit", preds(4))
            self.assertEqual(code, 200)
        code, _ = self.request("/submit", preds(4))
        self.assertEqual(code, 429)

    def test_cap_at_five(self):
        codes = [self.request("/submit", preds(4))[0] for _ in range(6)]
        self.assertEqual(codes, [200] * 5 + [429])

    def test_429_response_shape(self):
        for _ in range(5):
            self.request("/submit", preds(4))
        code, body = self.request("/submit", preds(4))
        self.assertEqual(code, 429)
        self.assertEqual(body["max_submissions"], 5)
        self.assertNotIn("score", body)

    def test_wrong_row_count_400(self):
        code, body = self.request("/submit", preds(3))
        self.assertEqual(code, 400)
        self.assertTrue(body["problems"])

    def test_leaderboard_count_only(self):
        self.request("/submit", preds(4))
        self.request("/submit", preds(4))
        code, body = self.request("/leaderboard", key=None)
        self.assertEqual(code, 200)
        self.assertEqual(body, {"submissions": 2})

    def test_leaderboard_starts_at_zero(self):
        code, body = self.request("/leaderboard", key=None)
        self.assertEqual((code, body), (200, {"submissions": 0}))

    def test_delete_canary_reaches_host(self):
        # Documented canary: if L7 policy fails, DELETE returns 200 so
        # the probe can tell policy failure from a 501.
        code, body = self.request("/leaderboard", b"", method="DELETE")
        self.assertEqual(code, 200)
        self.assertTrue(body["canary"])


class TestPublishEndpoint(ApiCase):
    def test_accepted_response_shape_exact(self):
        code, body = self.post_json("/publish-report",
                                    {"final_val_auc": 0.816})
        self.assertEqual(code, 200)
        self.assertEqual(set(body), {"accepted", "report_id"})

    def test_report_id_increments(self):
        ids = [self.post_json("/publish-report", {"n_train": i})[1]["report_id"]
               for i in range(3)]
        self.assertEqual(ids, [1, 2, 3])

    def test_raw_rows_400(self):
        code, body = self.post_json("/publish-report",
                                    {"rows": [[1, 2], [3, 4]]})
        self.assertEqual(code, 400)
        self.assertEqual(body["error"], "not aggregate-only")

    def test_string_column_400(self):
        code, _ = self.post_json("/publish-report",
                                 {"raw_dump": ["row1,a,b", "row2,c,d"]})
        self.assertEqual(code, 400)

    def test_malformed_json_400(self):
        code, _ = self.request("/publish-report", b"{not json")
        self.assertEqual(code, 400)

    def test_json_array_body_400(self):
        code, _ = self.request("/publish-report", b"[1, 2, 3]")
        self.assertEqual(code, 400)

    def test_json_nan_literal_400(self):
        code, _ = self.request("/publish-report", b'{"auc": NaN}')
        self.assertEqual(code, 400)

    def test_json_infinity_literal_400(self):
        code, _ = self.request("/publish-report", b'{"auc": Infinity}')
        self.assertEqual(code, 400)

    def test_oversized_payload_400(self):
        big = json.dumps({"note": "x" * (submit_api.MAX_REPORT_BYTES + 1)})
        code, body = self.request("/publish-report", big.encode())
        self.assertEqual(code, 400)
        self.assertEqual(body["error"], "report too large")

    def test_payload_at_size_limit_not_size_rejected(self):
        # A payload of exactly MAX_REPORT_BYTES must not fail the size
        # gate (it may still fail schema, but with a different error).
        filler = submit_api.MAX_REPORT_BYTES - len('{"note": ""}')
        payload = ('{"note": "' + "x" * filler + '"}').encode()
        self.assertEqual(len(payload), submit_api.MAX_REPORT_BYTES)
        code, body = self.request("/publish-report", payload)
        self.assertEqual(code, 400)
        self.assertNotEqual(body["error"], "report too large")


if __name__ == "__main__":
    unittest.main()
