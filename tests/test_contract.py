"""The leak budget: what a contract lets out, and how much that can be."""
import itertools
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "middleware")]
import contract  # noqa: E402
import guard  # noqa: E402
import submit_api  # noqa: E402

EXAMPLE = json.loads((ROOT / "middleware/example-contract.json").read_text())
UPDATE = ("POST", "/tickets/update")


def one(fields, **more):
    return {"max_bytes_out": 10**6, "routes": {
        "POST /x": {"max_requests": 1, "json": fields}}, **more}


class TestBudget(unittest.TestCase):
    def test_count_matches_every_sequence_that_gets_through(self):
        """Brute force: send every candidate body through the rules and
        count the different sequences that come out."""
        config = {"max_bytes_out": 9, "routes": {
            "POST /x": {"max_requests": 2, "json": {
                "a": {"int": [-1, 1]}, "b": {"choice": ["y", True]},
                "c": {"decimal": [0, 0.25, 1]}}},
            "GET /y": {"max_requests": 2}}}
        rules = contract.Contract(config)
        out = set()
        absent = object()
        for a, b, c in itertools.product(
                [absent, -2, -1, 0, 1, 2, 0.5, True, "1", None],
                [absent, "y", "n", True, False, 1],
                [absent, -0.0, 0, 0.1, 0.10000001, 0.2, 0.25, 0.3, "0.1"]):
            body = {k: v for k, v in zip("abc", (a, b, c)) if v is not absent}
            try:
                out.add(rules.rebuild(("POST", "/x"),
                                      json.dumps(body).encode()))
            except contract.Refused:
                pass
        self.assertEqual(len(out), rules.choices(("POST", "/x")))
        self.assertEqual(len(out), 4 * 3 * 4)
        # and every sequence, for two small routes
        small = [("x", i) for i in range(3)] + [("y", 0), ("y", 1)]
        listed = sum(1 for n in range(6)
                     for s in itertools.product(small, repeat=n)
                     if sum(r == "x" for r, _ in s) <= 2
                     and sum(r == "y" for r, _ in s) <= 3)
        self.assertEqual(contract.sequences([(2, 3), (3, 2)]), listed)

    def test_bytes_round_up(self):
        for count, size in ((1, 0), (2, 1), (256, 1), (257, 2), (65536, 2)):
            self.assertEqual(contract.as_bytes(count), size)

    def test_over_budget_is_refused(self):
        self.assertEqual(guard.config_problem(EXAMPLE), "")
        need = contract.Contract(EXAMPLE).budget
        self.assertEqual(need, 22)
        self.assertEqual(
            guard.config_problem({**EXAMPLE, "max_bytes_out": need}), "")
        self.assertIn("can carry 22 bytes", guard.config_problem(
            {**EXAMPLE, "max_bytes_out": need - 1}))

    def test_blindfolds_own_reports_agree(self):
        """The same formula gives the 54 bytes the README states."""
        bits = submit_api.report_capacity_bits()
        choices = round(2 ** (bits / submit_api.MAX_REPORTS))
        self.assertLessEqual(abs(contract.as_bytes(
            choices ** submit_api.MAX_REPORTS) - bits / 8), 1)


class TestRebuild(unittest.TestCase):
    rules = contract.Contract(EXAMPLE)

    def test_honest_update_is_rebuilt(self):
        out = self.rules.rebuild(
            UPDATE, b'{ "refund":12.50,\n"status":"solved", "ticket":7}')
        self.assertEqual(
            out, b'{"ticket": 7, "status": "solved", "refund": 12.5}')

    def test_everything_else_is_refused(self):
        for body in (b"", b"x", b"[]", b"[" * 9000, b"\xff",
                     b'{"note": "ann@example.com"}', b'{"ticket": 0}',
                     b'{"ticket": 7.5}', b'{"ticket": 7.0}',
                     b'{"ticket": true}', b'{"ticket": "7"}',
                     b'{"ticket": 1, "ticket": 2}', b'{"status": "Open"}',
                     b'{"status": ["open"]}', b'{"refund": 12.345}',
                     b'{"refund": NaN}', b'{"refund": Infinity}',
                     b'{"refund": 1' + b"0" * 400 + b"}", b'{"refund": null}'):
            with self.assertRaises(contract.Refused, msg=body):
                self.rules.rebuild(UPDATE, body)

    def test_refusal_says_what_may_be_sent(self):
        """OpenShell hands only this code to the agent, and only if it has
        the right form. It must not repeat what the agent sent."""
        long = contract.Contract(one({"a" * 60: {"int": [0, 1]},
                                      "B": {"int": [0, 1]}}))
        x = ("POST", "/x")
        for rules, route, body, code in (
                (self.rules, UPDATE, b'{"ticket": 1, "secret": 1}',
                 "extra_field_send_only_ticket_and_status_and_refund"),
                (self.rules, UPDATE, b'{"status": "secret"}',
                 "value_not_allowed_in_status"),
                (self.rules, UPDATE, b"secret", "body_not_json"),
                (self.rules, UPDATE, b'["secret"]', "body_not_a_json_object"),
                (self.rules, UPDATE, b'{"ticket": 1, "ticket": 2}',
                 "duplicate_field"),
                (long, x, b'{"secret": 1}', "extra_field"),
                (long, x, b'{"B": "secret"}', "value_not_allowed")):
            with self.assertRaises(contract.Refused) as caught:
                rules.rebuild(route, body)
            self.assertEqual(str(caught.exception), code)
            self.assertRegex(code, r"\A[a-z][a-z0-9_]{0,63}\Z")

    def test_bad_contracts(self):
        ok = {"int": [0, 1]}
        bad = [{}, {"routes": {}}, one({}), one({"a": {}}), one({"a": "text"}),
               one({"a": {"text": 100}}), one({"a": {"int": [1, 0]}}),
               one({"a": {"int": [0, 1.5]}}), one({"a": {"int": [0]}}),
               one({"a": {"decimal": [0, 1, 1.5]}}),
               one({"a": {"decimal": [0.11, 0.12, 1]}}),
               one({"a": {"choice": []}}), one({"a": {"choice": ["x", "x"]}}),
               one({"a": {"choice": [1]}}), one({"a": ok}, more=1),
               one({"a": ok}, max_bytes_out=-1)]
        for route in ("POST x", "POST /x?d=1", "DELETE /x", "POST /{id}",
                      "POST /x\n", "* /x"):
            bad.append({"max_bytes_out": 9,
                        "routes": {route: {"max_requests": 1}}})
        for rule in ({}, {"max_requests": 0}, {"max_requests": True},
                     {"max_requests": 1, "text": 1}):
            bad.append({"max_bytes_out": 9, "routes": {"POST /x": rule}})
        for config in bad:
            self.assertTrue(guard.config_problem(config), config)


class TestGuardWithContract(unittest.TestCase):
    def test_only_the_contract_routes_pass(self):
        # OpenShell hands the policy's numbers over as floats.
        rules = guard.load_rules(json.loads(json.dumps(EXAMPLE),
                                            parse_int=float))
        self.assertEqual(rules.cap(UPDATE), 5)
        self.assertEqual(guard.check_head(*UPDATE, "", [], rules.routes),
                         contract.MAX_BODY)
        for code, head in (
                ("route_not_allowed", ("POST", "/publish-report", "", [])),
                ("query_not_allowed", (*UPDATE, "d=1", [])),
                ("header_not_allowed", (*UPDATE, "", [("X-Note", "1")]))):
            with self.assertRaises(guard.Refused) as caught:
                guard.check_head(*head, rules.routes)
            self.assertEqual(str(caught.exception), code)
        for route, body, code in (
                (UPDATE, b'{"note": "x"}',
                 "extra_field_send_only_ticket_and_status_and_refund"),
                (("GET", "/tickets/next"), b"x", "body_not_allowed")):
            with self.assertRaises(guard.Refused) as caught:
                rules.rebuild(route, body)
            self.assertEqual(str(caught.exception), code)


if __name__ == "__main__":
    unittest.main()
