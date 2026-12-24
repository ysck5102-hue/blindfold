#!/usr/bin/env python3
"""OpenShell supervisor middleware: checks WHAT leaves on an allowed route.

A network policy decides which request may be made. It let 2,955 training
rows out on 2026-12-22, because they were packed into a request the policy
allows. OpenShell calls this service after the policy says yes and before
it injects the API key, so a request refused here never gets the key and
never leaves the sandbox.

For the three allowed routes, and nothing else:

- no query string, and no header except the three curl always sends,
  which are overwritten with constants
- GET /leaderboard     must have no body
- POST /publish-report 13 named fields; forwarded as rebuilt JSON
- POST /submit         one probability per row; forwarded rounded to
                       PREDICTION_DECIMALS decimals

The field rules are imported from submit_api.py, so the sandbox side and
the host side enforce one definition. So do the caps: per sandbox, 3
reports and 5 submissions leave, plus 20 leaderboard calls. The counts are
in memory and start again when the guard restarts.

With a contract in the policy's config instead of expected_rows, it does
the same for any other JSON API (contract.py).
"""
import argparse
import csv
import io
import json
import os
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import contract  # noqa: E402
import submit_api  # noqa: E402

NAME = "blindfold-guard"
VERSION = "1.2.0"
PREDICTION_DECIMALS = 4
MAX_PAYLOAD = submit_api.MAX_SUBMIT_BYTES
# Header values are replaced, so they carry nothing. Other names are refused.
# OpenShell does not show us credential, routing and connection headers;
# relay.py keeps those from the API.
FIXED_HEADERS = {"accept": "*/*", "user-agent": NAME,
                 "content-type": "application/octet-stream"}
ROUTES = {("GET", "/leaderboard"): 0,
          ("POST", "/publish-report"): submit_api.MAX_REPORT_BYTES,
          ("POST", "/submit"): submit_api.MAX_SUBMIT_BYTES}


MAX_FORWARDED = {"/publish-report": submit_api.MAX_REPORTS,
                 "/submit": submit_api.MAX_SUBMISSIONS,
                 "/leaderboard": 20}


class Refused(Exception):
    """Carries the reason code that OpenShell logs and returns."""


def check_head(method, path, query, headers, routes=ROUTES):
    """Largest body this request may have; Refused if the head is not
    exactly one of the three calls."""
    if (method, path) not in routes:
        raise Refused("route_not_allowed")
    if query:
        raise Refused("query_not_allowed")
    seen = [name.lower() for name, _ in headers]
    if any(name not in FIXED_HEADERS for name in seen):
        raise Refused("header_not_allowed")
    return routes[method, path]


def rebuild_report(body):
    try:
        obj = json.loads(body, object_pairs_hook=submit_api._unique_keys)
    except (ValueError, RecursionError):
        raise Refused("report_not_json") from None
    if submit_api.validate_report(obj):
        raise Refused("report_not_in_schema")
    return json.dumps(submit_api.canonical_report(obj)).encode()


def rebuild_predictions(body, rows):
    if submit_api.validate_predictions(body, rows):
        raise Refused("predictions_not_valid")
    out = ["id,prediction"]
    for i, row in enumerate(csv.DictReader(io.StringIO(body.decode()))):
        # + 0.0 turns -0.0 into 0.0
        value = round(float(row["prediction"]), PREDICTION_DECIMALS) + 0.0
        out.append(f"{i},{value:.{PREDICTION_DECIMALS}f}")
    return ("\n".join(out) + "\n").encode()


def rebuild_body(path, body, rows):
    """The bytes that may leave in place of `body`, or Refused."""
    if path == "/publish-report":
        return rebuild_report(body)
    if path == "/submit":
        return rebuild_predictions(body, rows)
    if body:
        raise Refused("body_not_allowed")
    return b""


class Counts:
    """How many requests each sandbox has sent out, per route."""

    def __init__(self):
        self._lock = threading.Lock()
        self._sent = {}

    def take(self, sandbox, route, cap):
        with self._lock:
            sent = self._sent.get((sandbox, route), 0)
            if sent >= cap:
                raise Refused("limit_reached")
            self._sent[sandbox, route] = sent + 1


class Rules:
    """Blindfold's own three routes."""
    routes = ROUTES

    def __init__(self, config):
        if set(config) != {"expected_rows"}:
            raise contract.Bad("config must have either expected_rows, or "
                               "max_bytes_out and routes")
        rows = config["expected_rows"]
        if (isinstance(rows, bool) or not isinstance(rows, (int, float))
                or rows != int(rows) or not 1 <= rows <= 100_000):
            raise contract.Bad("expected_rows must be an integer in "
                               "[1, 100000]")
        self.rows = int(rows)

    def cap(self, route):
        return MAX_FORWARDED[route[1]]

    def rebuild(self, route, body):
        return rebuild_body(route[1], body, self.rows)


class ContractRules:
    """Any other JSON API, from the contract in the policy."""

    def __init__(self, config):
        self.contract = contract.Contract(config)
        if self.contract.problem():
            raise contract.Bad(self.contract.problem())
        self.routes = {route: 0 if fields is None else contract.MAX_BODY
                       for route, (_, fields) in self.contract.routes.items()}

    def cap(self, route):
        return self.contract.routes[route][0]

    def rebuild(self, route, body):
        if not self.routes[route]:
            if body:
                raise Refused("body_not_allowed")
            return b""
        try:
            return self.contract.rebuild(route, body)
        except contract.Refused as problem:
            raise Refused(str(problem)) from None


def load_rules(config):
    """The rules a policy's `config` object asks for, or contract.Bad."""
    return (ContractRules if "routes" in config else Rules)(config)


def config_problem(config):
    """Problem text for the policy's `config` object, or ''."""
    try:
        load_rules(config)
    except contract.Bad as problem:
        return str(problem)
    return ""


def make_server(bind):
    """gRPC wiring. Needs grpcio and the generated stubs (Dockerfile)."""
    from concurrent import futures

    import extension_pb2 as ext
    import grpc
    import supervisor_middleware_pb2 as pb
    import supervisor_middleware_pb2_grpc as rpc
    from google.protobuf.json_format import MessageToDict

    base = "openshell.supervisor-middleware."
    request_phase = pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_CREDENTIALS

    counts = Counts()

    def deny(code):
        return pb.HttpRequestHookResult(deny=pb.HttpDenial(
            diagnostics=pb.MiddlewareDiagnostics(reason_code=code)))

    class Service(rpc.SupervisorMiddlewareServicer, rpc.HttpHooksServicer):
        def Describe(self, request, context):
            return pb.MiddlewareManifest(
                name=NAME, service_version=VERSION,
                bindings=[pb.MiddlewareBinding(
                    operation=pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_REQUEST,
                    phase=request_phase, max_payload_bytes=MAX_PAYLOAD)],
                extension=ext.PeerMetadata(
                    protocol_version=ext.ProtocolVersion(major=1, minor=0),
                    implementation_name=NAME, implementation_version=VERSION,
                    supported_capabilities=[base + "contract",
                                            base + "http-hooks"],
                    required_capabilities=[base + "http-hooks"]))

        def ValidateConfig(self, request, context):
            problem = config_problem(MessageToDict(request.config))
            return pb.ValidateConfigResponse(valid=not problem,
                                             reason=problem)

        def EvaluateHttpRequestHook(self, events, context):
            try:
                yield from self._evaluate(events)
            except Refused as refusal:
                yield deny(str(refusal))

        def _evaluate(self, events):
            head = next(events).preflight
            target = head.request.target
            headers = [(h.name, h.value) for h in head.request.headers]
            try:
                rules = load_rules(MessageToDict(head.config))
            except contract.Bad:
                raise Refused("bad_config") from None
            route = target.method, target.path
            limit = check_head(*route, target.query, headers, rules.routes)
            if limit == 0 and head.declared_body_bytes:
                raise Refused("body_not_allowed")
            if pb.HTTP_BODY_MODE_WHOLE_BODY not in head.permitted_body_modes:
                raise Refused("cannot_inspect")  # for example gzip
            fixed = [pb.HeaderMutation(write=pb.WriteHeader(
                name=n, value=v,
                on_existing=pb.EXISTING_HEADER_ACTION_OVERWRITE))
                for n, v in FIXED_HEADERS.items()]
            yield pb.HttpRequestHookResult(
                preflight_result=pb.HttpPreflightResult(
                    inspect=pb.HttpInspect(whole_body=pb.HttpWholeBodyMode(
                        max_body_bytes=min(limit or 1,
                                           head.limits.max_whole_body_bytes)
                    )), header_mutations=fixed))
            for event in events:
                kind = event.WhichOneof("event")
                if kind == "whole_body":
                    if event.whole_body.trailers:
                        raise Refused("trailer_not_allowed")
                    body = rules.rebuild(route, event.whole_body.data)
                    counts.take(head.context.sandbox_id, route,
                                rules.cap(route))
                    yield pb.HttpRequestHookResult(
                        whole_body_result=pb.HttpWholeBodyResult(
                            replacement=body))
                    return
                if kind == "session_end":
                    return

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=16),
                         options=[("grpc.max_receive_message_length",
                                   4_718_592)])
    service = Service()
    rpc.add_SupervisorMiddlewareServicer_to_server(service, server)
    rpc.add_HttpHooksServicer_to_server(service, server)
    if not server.add_insecure_port(bind):
        raise SystemExit(f"cannot listen on {bind}")
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bind", default="127.0.0.1:50061")
    server = make_server(parser.parse_args().bind)
    server.start()
    print(f"{NAME} {VERSION} ready", flush=True)
    server.wait_for_termination()
