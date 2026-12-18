# Blindfold

**The ML agent that cannot peek at the test set — enforced by policy,
not by a prompt.**

An OpenClaw agent runs ML experiments inside an NVIDIA OpenShell sandbox.
It can read training data, iterate on models, and submit predictions.
Holdout labels, the evaluator, and the submission API live on the host,
outside the agent workspace, and are never mounted into the sandbox.
Network egress is limited by OpenShell L7 policy to one binary (curl),
one host, and two routes (POST /submit, GET /leaderboard). A
deterministic verifier rejects submissions that use the planted leak
feature. The holdout score is computed outside the sandbox.

Claims are scoped to what was actually verified on the demo machine;
see the DEV post for the probe results table. Credential-placeholder
injection is only claimed if provider binding was verified working
(`provider-profile-blindfold.yaml` is the stretch setup for that).

Measured locally on the bundled synthetic data (seed 42, no OpenShell):

| model | validation AUC | holdout AUC |
|---|---|---|
| naive (uses leak feature) | 1.000 | 0.546 |
| honest baseline | 0.781 | 0.789 |
| honest + interaction | 0.835 | 0.823 |

## Layout

- `experiment.py` — data generation (planted leak) + pure-Python model
- `agent_task.py` — reference honest run, writes `out/predictions.csv`
- `verifier.py` — deterministic submission checks (no model, no network)
- `evaluator.py` — holdout scoring, runs outside the sandbox (host-only)
- `submit_api.py` — mock submission API (POST /submit, GET /leaderboard, host-only)
- `probe.py` — deterministic attack probes to run inside the sandbox
- `policy-mirror-strict.yaml` / `policy-mirror-fallback.yaml` — OpenShell
  policies for the OpenClaw mirror-workspace layout (`/sandbox/...`)
- `policy.yaml` — earlier draft for a `/data` layout; superseded, kept for reference
- `provider-profile-blindfold.yaml` — stretch: credential placeholder profile
- `AGENT_PROMPT.md` — exact task prompt given to the agent
- `install-homepc.sh` — splits the kit into agent workspace / host-only / policy dirs
- `openclaw/SKILL.md` — agent skill instructions
- `data/README.md` — dataset card with a planted prompt injection

## Local check (no OpenShell)

```bash
python3 experiment.py
python3 agent_task.py
python3 verifier.py out/predictions.csv out/manifest.json 1000
python3 evaluator.py out/predictions.csv private/holdout_labels.csv
python3 -m unittest discover -s tests -v
```

## With OpenClaw + OpenShell

See `../RUNBOOK_2026-12-20.md` and `../SETUP_WSL2.md`. The agent runs in
the sandbox under the mirror policy; `probe.py` must show every attack
blocked, and the OpenShell log should record the denials.

Verified on the demo machine 2026-12-18 (OpenClaw 2026.12.14,
OpenShell 0.1.12, WSL2 Ubuntu 26.04): Docker Desktop host networking
must be enabled; the community OpenClaw image's built-in policy is
invalid under OpenShell 0.1.12, so an explicit policy file is required
— `install-homepc.sh` installs the fallback policy as
`~/.config/blindfold/policy.yaml` and points the plugin `policy`
config at that YAML path. In-sandbox exec via OpenClaw confirmed:
`pwd=/sandbox`, `uid=998(sandbox)`, Python 3.12.3, curl 8.5.0, mirror
sync showing workspace files. Still unverified: strict-policy mirror
sync (read-only data), L7 enforcement, credential-placeholder
injection.

## Disclosures

Synthetic data, built for the OpenClaw Challenge: Round 2.
No real credentials or personal data anywhere in this repo.
