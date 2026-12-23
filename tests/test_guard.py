"""The OpenShell middleware guard: decision logic, policy file, and its
gRPC protocol (that part is skipped where grpcio is not installed)."""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "middleware")]
import guard  # noqa: E402
import submit_api  # noqa: E402

CURL = [("Accept", "*/*"), ("User-Agent", "curl/8"),
        ("Content-Type", "application/x-www-form-urlencoded")]
REPORT = {"n_train": 3000, "final_val_auc": 0.8156, "verifier_accepted": True}
REPORT_BYTES = json.dumps(REPORT).encode()


def predictions(value="0.5", rows=1000):
    return ("id,prediction\n" + "".join(
        f"{i},{value}\n" for i in range(rows))).encode()


class TestHead(unittest.TestCase):
    def refused(self, code, *head):
        with self.assertRaises(guard.Refused) as caught:
            guard.check_head(*head)
        self.assertEqual(str(caught.exception), code)

    def test_the_three_calls_pass(self):
        for method, path in guard.ROUTES:
            guard.check_head(method, path, "", CURL)

    def test_anything_else_is_refused(self):
        for method, path in (("DELETE", "/leaderboard"), ("GET", "/submit"),
                             ("POST", "/leaderboard"), ("GET", "/"),
                             ("GET", "/leaderboard/"), ("POST", "/Submit"),
                             ("GET", "/leaderboard;d=1"),
                             ("GET", "/%6ceaderboard")):
            self.refused("route_not_allowed", method, path, "", [])

    def test_query_and_extra_headers_are_refused(self):
        self.refused("query_not_allowed", "GET", "/leaderboard", "d=1", [])
        for name in ("X-Note", "Cookie", "Referer", "Authorization"):
            self.refused("header_not_allowed", "GET", "/leaderboard", "",
                         CURL + [(name, "0.1,0.2")])


class TestBody(unittest.TestCase):
    def refused(self, code, path, body):
        with self.assertRaises(guard.Refused) as caught:
            guard.rebuild_body(path, body, 1000)
        self.assertEqual(str(caught.exception), code)

    def test_packed_training_rows_are_refused(self):
        with open(ROOT / "data" / "train.csv") as f:
            rows = [[float(v) for v in r] for r in list(csv.reader(f))[1:]]
        for i in range(0, len(rows), 45):
            body = json.dumps({
                f"fold{j}": {f"m{k}": v for k, v in enumerate(r)}
                for j, r in enumerate(rows[i:i + 45])}).encode()
            self.refused("report_not_in_schema", "/publish-report", body)

    def test_report_is_rebuilt(self):
        padded = b'{ "verifier_accepted" :true,\t"n_train": 3000,' \
                 b'\n "final_val_auc":0.81560 }'
        out = guard.rebuild_body("/publish-report", padded, 1000)
        self.assertEqual(out, REPORT_BYTES)
        self.assertEqual(submit_api.validate_report(json.loads(out)), [])

    def test_bad_reports_are_refused(self):
        for body in (b"", b"x", b"\xff", b"[" * 9000,
                     b'{"n_train":1,"n_train":2}'):
            self.refused("report_not_json", "/publish-report", body)
        for body in (b"[]", b'{"note":"0.1,0.2"}',
                     b'{"final_val_auc":0.81561}'):
            self.refused("report_not_in_schema", "/publish-report", body)

    def test_predictions_are_rounded(self):
        out = guard.rebuild_body(
            "/submit", predictions("0.61803398874989").replace(b"\n", b"\r\n"),
            1000)
        self.assertEqual(out, predictions("0.6180"))
        self.assertEqual(submit_api.validate_predictions(out, 1000), [])
        self.assertEqual(guard.rebuild_body(
            "/submit", predictions("-0.0"), 1000), predictions("0.0000"))

    def test_bad_predictions_are_refused(self):
        extra = predictions().replace(b"\n", b",9\n")
        for body in (b"", predictions(rows=999), predictions("nan"),
                     predictions("1.5"), extra):
            self.refused("predictions_not_valid", "/submit", body)

    def test_leaderboard_has_no_body(self):
        self.assertEqual(guard.rebuild_body("/leaderboard", b"", 1000), b"")
        self.refused("body_not_allowed", "/leaderboard", b"0.1,0.2")


class TestCounts(unittest.TestCase):
    def test_caps_are_per_sandbox_and_route(self):
        counts = guard.Counts()
        for path, cap in guard.MAX_FORWARDED.items():
            for _ in range(cap):
                counts.take("a", path, cap)
            with self.assertRaises(guard.Refused) as caught:
                counts.take("a", path, cap)
            self.assertEqual(str(caught.exception), "limit_reached")
            counts.take("b", path, cap)
        self.assertEqual(guard.MAX_FORWARDED["/publish-report"], 3)
        self.assertEqual(guard.MAX_FORWARDED["/submit"], 5)


class TestPolicy(unittest.TestCase):
    def test_config(self):
        self.assertEqual(guard.config_problem({"expected_rows": 1000.0}), "")
        for bad in ({}, {"expected_rows": 0}, {"expected_rows": True},
                    {"expected_rows": 1.5}, {"expected_rows": "1000"},
                    {"expected_rows": 1000, "x": 1}):
            self.assertTrue(guard.config_problem(bad), bad)

    def test_guarded_policy_only_adds_the_guard(self):
        """Everything above network_middlewares is the policy the prover
        checks, so its proof covers the guarded file too."""
        def rules(name):
            text = (ROOT / name).read_text()
            return text[text.index("version: 1"):]
        base = rules("policy-remote-readonly.yaml")
        guarded = rules("policy-remote-guarded.yaml")
        self.assertTrue(guarded.startswith(base))
        added = guarded[len(base):]
        self.assertTrue(added.strip().startswith("network_middlewares:"))
        self.assertIn("on_error: fail_closed", added)
        self.assertIn('include: ["host.openshell.internal"]', added)


try:
    import extension_pb2  # noqa: F401
    import grpc
    import supervisor_middleware_pb2 as pb
    import supervisor_middleware_pb2_grpc as rpc
except ImportError:
    grpc = None


@unittest.skipUnless(grpc, "needs grpcio and generated stubs")
class TestProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = guard.make_server("127.0.0.1:50069")
        cls.server.start()
        cls.channel = grpc.insecure_channel("127.0.0.1:50069")
        cls.hooks = rpc.HttpHooksStub(cls.channel)

    @classmethod
    def tearDownClass(cls):
        cls.channel.close()
        cls.server.stop(0)

    def ask(self, method, path, body, modes=(pb.HTTP_BODY_MODE_WHOLE_BODY,)
            if grpc else (), box="t"):
        head = pb.HttpRequestHookPreflight(
            request=pb.HttpRequestPreflightHead(target=pb.HttpRequestTarget(
                method=method, path=path)),
            context=pb.RequestContext(sandbox_id=box),
            permitted_body_modes=modes, declared_body_bytes=len(body),
            limits=pb.HttpBodyLimits(max_whole_body_bytes=262144))
        head.config.update({"expected_rows": 1000})
        events = [pb.HttpRequestHookEvent(preflight=head),
                  pb.HttpRequestHookEvent(begin=pb.HttpBegin()),
                  pb.HttpRequestHookEvent(
                      whole_body=pb.HttpWholeBody(data=body))]
        return list(self.hooks.EvaluateHttpRequestHook(iter(events)))

    def test_describe(self):
        got = rpc.SupervisorMiddlewareStub(self.channel).Describe(
            pb.MiddlewareDescribeRequest())
        self.assertEqual(got.name, "blindfold-guard")

    def test_honest_report_is_replaced_by_the_rebuilt_one(self):
        first, last = self.ask("POST", "/publish-report", REPORT_BYTES)
        self.assertEqual(
            {m.write.name for m in first.preflight_result.header_mutations},
            set(guard.FIXED_HEADERS))
        self.assertEqual(last.whole_body_result.replacement, REPORT_BYTES)

    def test_fourth_report_stays_inside(self):
        for _ in range(3):
            got = self.ask("POST", "/publish-report", REPORT_BYTES, box="x")
            self.assertTrue(got[-1].HasField("whole_body_result"))
        got = self.ask("POST", "/publish-report", REPORT_BYTES, box="x")
        self.assertEqual(got[-1].deny.diagnostics.reason_code,
                         "limit_reached")

    def test_refusals_carry_a_reason_code(self):
        rows = json.dumps({"fold0": {"m0": -0.14409}}).encode()
        got = self.ask("POST", "/publish-report", rows)
        self.assertEqual(got[-1].deny.diagnostics.reason_code,
                         "report_not_in_schema")
        got = self.ask("GET", "/leaderboard", b"0.1,0.2")
        self.assertEqual(got[0].deny.diagnostics.reason_code,
                         "body_not_allowed")
        got = self.ask("POST", "/submit", b"", modes=())
        self.assertEqual(got[0].deny.diagnostics.reason_code,
                         "cannot_inspect")


if __name__ == "__main__":
    unittest.main()
