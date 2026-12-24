#!/usr/bin/env python3
"""A leak budget for the routes you allow.

An allow-list says where requests may go. A contract also says what each
allowed request may carry, so the most that can leave is a number:

    {"max_bytes_out": 24,
     "routes": {
       "POST /tickets/update": {
         "max_requests": 5,
         "json": {"ticket":       {"int": [1, 99999]},
                  "status":       {"choice": ["open", "waiting", "solved"]},
                  "refund":       {"decimal": [0, 50, 2]}}},
       "GET /tickets/next": {"max_requests": 20}}}

There is no free-text type: text is where data hides. The budget counts
every sequence of requests one sandbox can get through, with every allowed
value of every field used as a code. It does not cover the timing of
requests, what the agent's model provider sees, or the headers OpenShell
does not show the guard: relay.py keeps those from the API.

    python3 middleware/contract.py contract.json    prints the budget

guard.py enforces the same contract inside OpenShell, and rejects one that
can carry more than its own max_bytes_out, so no sandbox starts with it.
Standard library only.
"""
import json
import math
import re
import sys
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

MAX_BODY = 16_384


class Bad(ValueError):
    """A contract that cannot be used."""


class Refused(ValueError):
    """A body that breaks the contract. The text is a reason code for the
    agent: made from the contract only, never from what the agent sent."""


def _code(text, short):
    """OpenShell returns a reason code only in this form."""
    return text if re.fullmatch(r"[a-z][a-z0-9_]{0,63}", text) else short


def _is_number(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and abs(v) <= 2**53)  # also false for NaN


def _whole(v, low, high, what):
    """v as int. OpenShell passes the policy's numbers on as floats."""
    if not _is_number(v) or v != int(v) or not low <= v <= high:
        raise Bad(f"{what} must be a whole number in [{low}, {high}]")
    return int(v)


def _limits(rule, size, what):
    if (not isinstance(rule, list) or len(rule) != size
            or not all(_is_number(v) for v in rule) or rule[0] > rule[1]):
        raise Bad(f"{what} must be a list of {size} numbers, lowest first")
    return rule


def _field(name, rule):
    """(kind, details, how many values the field can take)"""
    if not isinstance(rule, dict) or len(rule) != 1:
        raise Bad(f"{name}: needs exactly one of int, decimal, choice")
    (kind, spec), = rule.items()
    if kind == "int":
        low, high = (_whole(v, -2**53, 2**53, name)
                     for v in _limits(spec, 2, name))
        return kind, (low, high), high - low + 1
    if kind == "decimal":
        low, high, places = _limits(spec, 3, name)
        places = _whole(places, 0, 9, f"{name}: decimal places")
        scale = 10 ** places
        first = (Decimal(str(low)) * scale).to_integral_value(ROUND_CEILING)
        last = (Decimal(str(high)) * scale).to_integral_value(ROUND_FLOOR)
        if last < first or max(abs(first), abs(last)) > 2**53:
            raise Bad(f"{name}: no usable values")
        return kind, (low, high, places), int(last - first) + 1
    if kind == "choice":
        if (not isinstance(spec, list) or not spec
                or not all(isinstance(v, (str, bool)) for v in spec)
                or len(set(spec)) != len(spec)):
            raise Bad(f"{name}: choice needs different texts or true/false")
        return kind, tuple(spec), len(spec)
    raise Bad(f"{name}: unknown type {kind!r}")


def sequences(routes):
    """How many different sequences of requests can get through, given
    (max_requests, different requests) per route. Exact."""
    ways = [1]  # ways[n]: sequences of n requests
    for cap, choices in routes:
        longer = [0] * (len(ways) + cap)
        for n, count in enumerate(ways):
            for k in range(cap + 1):
                longer[n + k] += count * math.comb(n + k, k) * choices ** k
        ways = longer
    return sum(ways)


def as_bytes(count):
    """Whole bytes needed to tell `count` cases apart, rounded up."""
    return ((count - 1).bit_length() + 7) // 8


class Contract:
    def __init__(self, config):
        if not isinstance(config, dict) or set(config) != {"max_bytes_out",
                                                           "routes"}:
            raise Bad("contract must have max_bytes_out and routes")
        self.limit = _whole(config["max_bytes_out"], 0, 10**9,
                            "max_bytes_out")
        if not isinstance(config["routes"], dict) or not 1 <= len(
                config["routes"]) <= 20:
            raise Bad("routes must name 1 to 20 routes")
        self.routes = {}
        for name, rule in config["routes"].items():
            match = re.fullmatch(r"(GET|POST|PUT|PATCH) (/[\w./-]*)", name,
                                 re.ASCII)
            if not match:
                raise Bad(f"{name!r}: write a route like 'POST /path'")
            if (not isinstance(rule, dict) or "max_requests" not in rule
                    or not set(rule) <= {"max_requests", "json"}):
                raise Bad(f"{name}: needs max_requests, and may have json")
            cap = _whole(rule["max_requests"], 1, 100,
                         f"{name}: max_requests")
            fields = rule.get("json")
            if fields is not None:
                if not isinstance(fields, dict) or not fields:
                    raise Bad(f"{name}: json must name its fields")
                fields = {f: _field(f"{name}: {f}", r)
                          for f, r in fields.items()}
            self.routes[match.groups()] = cap, fields
        self.budget = as_bytes(sequences(
            [(cap, self.choices(key))
             for key, (cap, _) in self.routes.items()]))

    def choices(self, key):
        """Different requests the route can carry. A field may be absent."""
        return math.prod(n + 1 for _, _, n in
                         (self.routes[key][1] or {}).values())

    def problem(self):
        if self.budget > self.limit:
            return (f"the allowed routes can carry {self.budget} bytes per "
                    f"sandbox, more than max_bytes_out = {self.limit}")
        return ""

    def rebuild(self, key, body):
        """The JSON that may leave in place of `body`, or Refused."""
        fields = self.routes[key][1]

        def unique(pairs):
            if len({k for k, _ in pairs}) != len(pairs):
                raise Refused("duplicate_field")
            return dict(pairs)
        try:
            sent = json.loads(body, object_pairs_hook=unique)
        except Refused:
            raise
        except (ValueError, RecursionError):
            raise Refused("body_not_json") from None
        if not isinstance(sent, dict):
            raise Refused("body_not_a_json_object")
        if not set(sent) <= set(fields):
            raise Refused(_code(
                "extra_field_send_only_" + "_and_".join(fields),
                "extra_field"))
        out = {}
        for name, (kind, spec, _) in fields.items():
            if name not in sent:
                continue
            value = sent[name]
            if kind == "choice":
                ok = any(type(value) is type(v) and value == v for v in spec)
            elif kind == "int":
                ok = type(value) is int and spec[0] <= value <= spec[1]
            else:
                ok = _is_number(value) and spec[0] <= value <= spec[1]
                if ok:
                    value = float(value)
                    ok = round(value, spec[2]) == value
                    value += 0.0  # -0.0 becomes 0.0
            if not ok:
                raise Refused(_code(f"value_not_allowed_in_{name}",
                                    "value_not_allowed"))
            out[name] = value
        return json.dumps(out).encode()


def main(path):
    with open(path, encoding="utf-8") as f:
        contract = Contract(json.load(f))
    print(f"{'route':<32}{'requests':>9}{'bytes, all requests':>21}")
    for key, (cap, _) in contract.routes.items():
        alone = as_bytes(sequences([(cap, contract.choices(key))]))
        print(f"{' '.join(key):<32}{cap:>9}{alone:>21}")
    print(f"\nAt most {contract.budget} bytes can leave one sandbox, in any "
          f"order of requests (limit: {contract.limit}).")
    if contract.problem():
        print("OVER BUDGET: OpenShell will not start a sandbox with this.")
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 middleware/contract.py CONTRACT.json")
    try:
        sys.exit(main(sys.argv[1]))
    except (Bad, OSError, json.JSONDecodeError) as problem:
        raise SystemExit(f"ERROR: {problem}")
