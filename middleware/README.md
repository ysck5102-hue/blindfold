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

A query string, an unexpected header, trailers, an encoded body, or any
other route is refused with `403 middleware_denied` and a reason code. The
three headers curl always sends are overwritten with constants. The field
rules are imported from `submit_api.py`, so OpenShell and the host API
enforce the same definition. If the guard is down, OpenShell refuses
everything, honest requests included.

`guard.py` is the whole service. `proto/` is copied unchanged from
OpenShell v0.1.12 (Apache-2.0). Dependencies: `grpcio` and `grpcio-tools`,
in the container only.

## Use it

After `install-homepc.sh`, from the repo root:

```bash
docker build -t blindfold-guard -f middleware/Dockerfile .
docker run -d --name blindfold-guard --restart unless-stopped --network host \
  --read-only --cap-drop ALL --security-opt no-new-privileges blindfold-guard

mkdir -p ~/.config/openshell/gateway.d
cp middleware/gateway-dropin.toml ~/.config/openshell/gateway.d/20-blindfold-guard.toml
systemctl --user restart openshell-gateway
openshell gateway info        # lists blindfold-guard

openclaw --profile blindfold config set plugins.entries.openshell.config.policy \
  ~/.config/blindfold/policy-remote-guarded.yaml
```

Start a new session key afterwards. While the guard is registered, the
gateway does not start without it. To undo: delete the drop-in, restart the
gateway, and set the policy back to `~/.config/blindfold/policy.yaml`.

`policy-remote-guarded.yaml` is `policy-remote-readonly.yaml` plus the
block that attaches the guard. If your test set does not have 1,000 rows,
change `expected_rows` in it.

## Limits

- It listens on localhost without authentication
  (`allow_insecure_transport`), which is meant for one machine.
- What still fits through: about 54 bytes in the reports, and about 1,660
  bytes per submission if every 4-decimal prediction is abused as a code.
  The timing of requests is not covered.
- The counts are in memory and restart with the guard. They are per
  sandbox, so a new sandbox gets new ones.
- `openshell-prover` answers "unsupported" for a policy with middleware. We
  prove the network part, and a test checks that the guarded file adds
  nothing but the guard.
- Supervisor middleware is a research preview in OpenShell 0.1.12.
