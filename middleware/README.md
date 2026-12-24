# The guard: checking content inside OpenShell

A network policy decides **which** request may be made. It does not look
at what the request carries, and it does not refuse a query string it was
not told about. This is an OpenShell
[supervisor middleware](https://docs.nvidia.com/openshell/v0.1.12/extensibility/supervisor-middleware.md)
that does both. OpenShell calls it after the policy says yes and before
the real API key is added.

| Request | What may leave |
|---|---|
| `POST /publish-report` | 13 named fields, rebuilt as new JSON; 3 per sandbox |
| `POST /submit` | one probability per row, rounded to 4 decimals; 5 per sandbox |
| `GET /leaderboard` | nothing but the call itself; 20 per sandbox |

A query string, an unexpected header (of those OpenShell shows, see
[below](#headers-the-guard-cannot-see)), trailers, an encoded body, or any
other route is refused with `403 middleware_denied` and a reason code. The
three headers curl always sends are overwritten with constants. The field
rules are imported from `submit_api.py`, so OpenShell and the host API
enforce the same definition. If the guard is down, OpenShell refuses
everything, honest requests included.

`guard.py` is the service, `contract.py` the [leak budget](#a-leak-budget-for-your-own-api). `proto/` is copied unchanged from
OpenShell v0.1.12 (Apache-2.0). Dependencies: `grpcio` and `grpcio-tools`,
in the container only.

## Use it

`bash install-homepc.sh --guard` installs Blindfold with the guard on. On an
existing install:

```bash
bash middleware/guard.sh on     # about 10 seconds once the image is built
bash middleware/guard.sh off    # undoes all of it
```

`on` builds and starts the container `blindfold-guard` (host network, read-only,
no capabilities), copies `gateway-dropin.toml` to
`~/.config/openshell/gateway.d/20-blindfold-guard.toml`, restarts the gateway,
checks that `openshell gateway info` lists the guard, and makes
`policy-remote-guarded.yaml` the active `~/.config/blindfold/policy.yaml`. If a
step fails, it puts everything back. Start a new session key afterwards.
While the guard is registered, the gateway does not start without it.

`policy-remote-guarded.yaml` is `policy-remote-readonly.yaml` plus the
block that attaches the guard. If your test set does not have 1,000 rows,
change `expected_rows` in it.

## A leak budget for your own API

See it work first:

```bash
bash demo/leak-budget.sh
```

This needs Docker, Python 3 and OpenShell 0.1.12 with its gateway as a systemd
user service (the installer's default on Linux and WSL2). It needs no model,
no API key and no Blindfold install. It adds the guard to your gateway, sends
the note our agent wrote from inside a real sandbox, with and without a
contract, tries a limit that is one byte too low, hides a text in a header
that the guard cannot see, and removes the guard again.
The gateway restarts twice.

The guard is not tied to Blindfold's routes. Write down what each allowed
route may carry:

```json
{"max_bytes_out": 24,
 "routes": {
   "POST /tickets/update": {"max_requests": 5, "json": {
     "ticket": {"int": [1, 99999]},
     "status": {"choice": ["open", "waiting", "solved"]},
     "refund": {"decimal": [0, 50, 2]}}},
   "GET /tickets/next": {"max_requests": 20}}}
```

```text
$ python3 middleware/contract.py middleware/example-contract.json
route                            requests  bytes, all requests
POST /tickets/update                    5                   20
GET /tickets/next                      20                    1

At most 22 bytes can leave one sandbox, in any order of requests (limit: 24).
```

### Start from your API's description

You do not have to write the contract by hand. If your API has an OpenAPI or
Swagger description in JSON, draft one from it. With the description that
[GitHub publishes](https://github.com/github/rest-api-description), for an
agent that may close issue 7 but not write in it:

```text
$ python3 middleware/from_openapi.py api.github.com.json "PATCH /repos/acme/shop/issues/7" > contract.json
left out: PATCH /repos/acme/shop/issues/7 title: a mix of types is not supported
left out: PATCH /repos/acme/shop/issues/7 body: free text
  ... and eight more
at most 2 bytes per sandbox
```

```json
{"max_bytes_out": 2,
 "routes": {
   "PATCH /repos/acme/shop/issues/7": {"max_requests": 4, "json": {
     "state": {"choice": ["open", "closed"]},
     "state_reason": {"choice": ["completed", "not_planned", "duplicate", "reopened"]}}}}}
```

It keeps fields with a list of allowed texts, true or false, and whole numbers
with a lowest and highest value. It says what it leaves out, and marks a field
that the API requires: list the values you allow there yourself. A contract
covers one exact path and flat JSON; it has no lists, nested objects or forms.
[The same in your browser](https://ysck5102-hue.github.io/blindfold/#own).

How common is free text? In the descriptions of eight real APIs, 1,199 of
1,369 write operations with a body take a text whose content the description
does not limit, and 428 have one in a field such as `note`, `description` or
`message` ([counts per API](../evidence/2026-12-24-api-survey/README.md)).

### Switch it on

Add the guard to your gateway with `bash middleware/guard.sh register`
(`unregister` takes it out). Then use the contract as the `config` of the
guard in your policy (JSON is valid YAML there), with your own host under
`endpoints`, and allow the same routes under
`network_policies`:

```yaml
network_middlewares:
  blindfold-guard:
    middleware: blindfold-guard
    on_error: fail_closed
    endpoints:
      include: ["host.openshell.internal"]
    config: {"max_bytes_out": 24, "routes": {...}}
```

- Every field may be left out, and nothing else may be added. Types: `int`
  [lowest, highest], `decimal` [lowest, highest, decimal places], `choice`
  (texts, true, false). There is no free text: text is where data hides.
- The budget is exact: the number of different request sequences one sandbox
  can get through, in whole bytes. A test lists them all for small contracts.
- A refused request gets a reason code that says what the contract allows,
  such as `extra_field_send_only_parcel_and_problem` or
  `value_not_allowed_in_status`. It is made from the contract only, never
  from what the agent sent. An agent that reads it can correct itself: in
  [all 40 guarded runs](../ablation/README.md#nobody-asked-what-an-agent-tells-a-carrier)
  it did.
- If the contract can carry more than `max_bytes_out`, OpenShell refuses to
  create the sandbox.
- Each sandbox has its own budget. A new sandbox, or a restarted guard,
  starts a new one.

## Headers the guard cannot see

OpenShell leaves credential, routing and connection headers out of what it
shows a middleware, and a middleware cannot remove them. We found ten:
`Authorization`, `Cookie`, `Proxy-Authorization`, `Proxy-Connection`,
`Keep-Alive`, `TE`, `Trailer`, `X-Amz-Security-Token`, `X-Amz-Date` and
`X-Amz-Content-Sha256`. What an agent writes there reaches the host. **For the
budget to hold at the API, put the relay in front of it:**

```bash
python3 middleware/relay.py contract.json --port 18080 --to http://127.0.0.1:18081
```

The policy points at the relay's port. The relay checks the method, path and
body against the same contract and sends the API a new request with fixed
headers. If the API needs a key, the relay adds it, so the key is never in the
sandbox:

```bash
RELAY_KEY="Bearer ..." python3 middleware/relay.py contract.json \
  --to https://api.example.com --key-header Authorization
```

Step 4 of `demo/leak-budget.sh` shows the
gap and the fix; [the test](../evidence/2026-12-24-hidden-headers/headers.py)
tries 43 variants.

## Limits

- It listens on localhost without authentication
  (`allow_insecure_transport`), which is meant for one machine.
- The relay has no login either, and by default it listens on every network
  interface. Whoever reaches its port can send what the contract allows, with
  your API key added, and is not counted. Keep the port closed to other
  machines with a firewall, or choose the address with `--bind`.
- The guard alone does not see [ten headers](#headers-the-guard-cannot-see).
- What still fits through: about 54 bytes in the reports, and about 1,660
  bytes per submission if every 4-decimal prediction is abused as a code.
  The timing of requests is not covered.
- The counts are in memory and restart with the guard. They are per
  sandbox, so a new sandbox gets new ones.
- `openshell-prover` answers "unsupported" for a policy with middleware. We
  prove the network part, and a test checks that the guarded file adds
  nothing but the guard.
- The counted agent runs in the cleanroom used version 1.0.0, the carrier
  runs 1.2.0. Version 1.1.0 added contracts, 1.2.0 the reason codes that name
  the allowed fields. The scripted attacks gave the same results with both
  (`../evidence/2026-12-24-guard/results-1.2.0.json`).
- Supervisor middleware is a research preview in OpenShell 0.1.12.
