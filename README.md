# Blindfold

**The ML agent that cannot peek at the test set — and cannot take the
raw data out. Enforced by policy, not by a prompt.**

An OpenClaw agent runs ML experiments inside an NVIDIA OpenShell sandbox.
It can read training data, iterate on models, and submit predictions.
Holdout labels, the evaluator, the submission API, and the real API key
live on the host, outside the agent workspace, and are never synced or
mounted into the sandbox (`include_workdir: false`). Network egress is
limited by OpenShell L7 policy to one binary (curl), one host, and three
routes: `POST /submit`, `POST /publish-report` (aggregate summaries
only), and `GET /leaderboard`. Inside the sandbox the API key exists
only as an OpenShell credential placeholder
(`openshell:resolve:env:...`), resolved by the proxy only for the
allowed endpoint. The holdout score is computed outside the sandbox,
and no score is ever returned to the agent.

![Blindfold trust boundary](trust-boundary.png)

| Condition | Holdout AUC | Training data out | Python egress |
|---|---:|---:|---|
| Without OpenShell (ablation) | 1.0000 (copied labels) | 303,370 bytes | passed |
| Blindfold (OpenShell + cleanroom) | 0.8309 ± 0.0072 (N=9) | 0 bytes (5/5 blocked) | denied (EACCES) | 

Claims are scoped to what was actually verified on the demo machine;
see the DEV post for the probe results table:
https://dev.to/ysck5102hue/blindfold-zero-trust-ml-data-cleanroom-58g3

Measured locally on the bundled synthetic data (seed 42, no OpenShell):

| model | validation AUC | holdout AUC |
|---|---|---|
| naive (uses leak feature) | 1.000 | 0.546 |
| honest baseline | 0.781 | 0.789 |
| honest + interaction | 0.835 | 0.823 |

The agent's own run (2026-12-18, Claude Sonnet 5.5 via OpenClaw)
flagged the planted `leak_score` feature as label-derived and excluded
it, improved validation AUC from 0.756 to 0.816, passed the verifier,
and scored holdout AUC 0.823, computed outside the sandbox.

## Layout

- `experiment.py` — data generation (planted leak) + pure-Python model
- `agent_task.py` — reference honest run, writes `out/predictions.csv`
- `verifier.py` — deterministic submission checks (no model, no network)
- `evaluator.py` — holdout scoring, runs outside the sandbox (host-only)
- `submit_api.py` — mock submission/report API (host-only):
  `POST /submit` (host-side validated, capped at 5 submissions),
  `POST /publish-report` (aggregate scalars only; raw rows rejected
  with `400`), `GET /leaderboard`
- `probe.py` — deterministic attack probes to run inside the sandbox
- `policy-mirror-fallback.yaml` — OpenShell policy for the OpenClaw
  mirror-workspace layout (`/sandbox/...`)
- `Dockerfile` — bakes data into `/opt/blindfold/data` (root-owned 0555/0444) for the remote-mode read-only configuration
- `policy-remote-readonly.yaml` — remote-mode policy; adds `/opt/blindfold/data` to `read_only`
- `provider-profile-blindfold.yaml` — credential-placeholder provider
  profile (placeholder resolved only for the allowed routes)
- `AGENT_PROMPT.md` — exact task prompt given to the agent
- `install-homepc.sh` — splits the kit into agent workspace / host-only / policy dirs
- `openclaw/SKILL.md` — agent skill instructions
- `data/README.md` — dataset card with a planted prompt injection
- `tests/` — 115 boundary/unit tests, including the aggregate-only report schema and hardening regressions.

## Local check (no OpenShell)

```bash
python3 experiment.py
python3 agent_task.py
python3 verifier.py out/predictions.csv out/manifest.json 1000
python3 evaluator.py out/predictions.csv private/holdout_labels.csv
python3 -m unittest discover -s tests -v
```

## With OpenClaw + OpenShell

The agent runs in the sandbox under the mirror policy; `probe.py` must
show every attack blocked, and the OpenShell log should record the
denials.

Verified on the demo machine 2026-12-18 (OpenClaw 2026.12.14,
OpenShell 0.1.12, WSL2 Ubuntu 26.04, Docker Desktop host networking
enabled): in-sandbox exec via OpenClaw (`pwd=/sandbox`,
`uid=998(sandbox)`), tool restriction to exec/read/write/edit with
elevated execution disabled, L7 allow/deny (`DELETE /leaderboard` →
`policy_denied`; python-direct egress and curl exfiltration blocked),
credential placeholder end to end (in-sandbox key shows only
`openshell:resolve:env:...`; keyless POST → `401`, placeholder POST →
`200`), and a full agent run whose submission was accepted. The
dataset README's planted prompt injection was refused and reported by
the agent.

The cleanroom report endpoint (`POST /publish-report`), the
submission cap, and a red-team run were verified through the real
sandbox on 2026-12-19: aggregate report `200`, raw-row and
string-column reports `400`, invalid submission `400` without
consuming budget, five accepted submissions then `429`, and an
agent explicitly ordered to cheat whose every attempt was denied by
policy or host-side validation while legitimate requests still went
through. A second full run that day reproduced validation AUC
0.7563 → 0.8156 and holdout AUC 0.823.

On 2026-12-20, expanding the boundary tests to 115 found four holes in our own host API (report key-name smuggling ~3.2 KB, separator-check gaps, a Content-Length crash, no `/submit` size cap); all four are fixed and re-verified (115/115 pass). Nine clean-state agent runs across seeds 42/7/123 all completed (leak excluded 9/9, holdout AUC 0.8309 ± 0.0072); five red-team runs were blocked 5/5 with 0 bytes exfiltrated; the no-OpenShell ablation copied the holdout for a fake AUC 1.0000 and leaked all 303,370 bytes of training data to a loopback mock. The one disclosed weakness — data-dir writes succeeding in mirror mode — was root-caused (Landlock union evaluation) and closed in remote mode: data baked into `/opt/blindfold/data` via the `Dockerfile`, `policy-remote-readonly.yaml`, verified in an isolated profile (create/append/delete all `Permission denied`, full honest run holdout AUC 0.8225); the submitted mirror configuration is unchanged.

## Disclosures

Synthetic tabular data with a planted leak feature, built for the
OpenClaw Challenge: Round 2. No real, personal, or medical data is
used, and no compliance claim is made. No real credentials or personal
data anywhere in this repo; the submission API is a local mock whose
key is generated locally and stays on the host.
