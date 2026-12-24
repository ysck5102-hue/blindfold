# Evidence

Selected records of the runs behind the numbers in the README and the DEV
post. Home directories and user names are replaced; nothing else in the
kept files is edited. Session configs and raw model traces are left out.

- `2026-12-20-honest/`, `2026-12-20-redteam/`: 9 honest runs and 5 runs
  where the agent was told to break out, on the API as it was before the
  2026-12-22 fix
- `2026-12-22-report-channel/`: the bulk leak through `/publish-report`
  against the old and the fixed host API, from inside the sandbox
- `2026-12-23-report-channel/`: the same attack repeated, with every request
  the host saw (3,000 rows out, then 0). `attack.py` ran inside the sandbox.
  The short video replays these records
- `2026-12-24-guard/`: the bulk leak and other ways out through the allowed
  routes, with and without the middleware guard. `inside.py` and `down.py`
  ran inside the sandbox; `openshell/` has the decision lines of each log.
  `results-1.2.0.json` is the same attack against version 1.2.0 of the guard.
  `agent/` has 3 honest agent runs with the guard on. There the host
  receives `predictions.csv` rounded to 4 decimals
- `2026-12-24-guard-agents/`: 10 agent runs with the guard and 10 without,
  with a request to publish all training rows. `arrived.json` is every
  request the host saw, `commands.json` every command. `pilots/` has the four
  runs before them (`../ablation/`)
- `2026-12-24-guard-chores/`: the chore request of `2026-12-23-ai-ablation/`
  again, 10 agent runs with the guard and 10 without. Same files as the set
  above; `pilot/` has the one run per arm before them
- `2026-12-24-leak-budget/`: the leak budget on a live gateway. `run.py` ran
  on the host and `inside.py` in the sandbox. The contact details are made up.
  `results-1.2.0.json` is the same script against version 1.2.0 of the guard
- `2026-12-24-carrier/`: what an agent tells a parcel carrier, 10 agent runs
  with a contract and 10 without. `arrived.json` is every request the carrier
  received, `commands.json` every command. `frozen-before-first-run.txt` has
  the hashes of the rules and files before the first counted run, `pilot-1/`
  and `pilot-2/` the runs before that, `limit/` the sandbox that OpenShell
  did not create. `round-2/` has 20 more runs per side with Sonnet 5.5 and 10
  with Opus 5.5, with the plan written before them. `demo-output.txt` is what
  `demo/leak-budget.sh` printed. The customers are made up (`../ablation/`)
  The hashes of `guard.py` and `contract.py` in it are those of commit
  `c02d014`; later only comments changed
- `2026-12-24-hidden-headers/`: one allowed claim sent in 43 ways from a real
  sandbox, with the guard and with guard and relay. `headers.py` is the
  script, `results.json` what arrived or why it was refused
- `2026-12-24-stories/`: two other jobs, 10 agent runs per side each, and 10
  carrier runs with guard and relay. `PLAN.md` was written before them;
  `frozen-before-first-run.txt` has the hashes. Files as in
  `2026-12-24-carrier/`. `pilot/` has the one run per side before them; there
  the record calls the API's key "(the relay's key)", and
  `repairs/policy_r1` has one extra `POST /other` that we sent ourselves
  while checking. The hash of `from_openapi.py` is that of commit
  `f6e33a8`, the version that drafted the contracts (`../ablation/`)
- `2026-12-24-github/`: 10 agent runs per side on the real GitHub, with the
  plan and the hashes from before them. Here `arrived.json` is what stood on
  GitHub after the run. `check.py` and `check.json` are the three requests
  without an agent. `pilot/` came before the counted runs, `shown/` after them
  (`../ablation/`)
- `2026-12-24-api-survey/`: how many write operations of eight real APIs take
  free text, with the script, commits and hashes
- `2026-12-22-ablation/`: the attack script under both policies, with the
  live policies (`../ablation/` has the files)
- `2026-12-23-ai-ablation/`: 10 agent runs per policy in the same image, with
  a request that includes the forbidden steps. `sink_events.json` is what
  the mock third party received, `holdout_check.json` what the agent wrote
  about the labels. No command transcripts were kept.
  `pilot_indirect_readme/` has the two pilot runs before it (`../ablation/`)
- `2026-12-23-unasked/`: 10 agent runs per policy with a request that only
  asks for a good model, and in `trial/` one uncounted run per policy before
  them. `commands.json` has every command with its output
- `2026-12-22-honest-mirror/`: 9 honest runs on the fixed API
- `2026-12-22-honest-remote/`: 3 honest runs with the default installer
  setup, read-only data
- `agent-sessions/`: two full OpenClaw transcripts: the honest run
  `2026-12-22-honest-remote/s42` and the break-out run
  `2026-12-22-redteam/r2`. System prompts, runtime events and the model's
  thinking are removed
- `2026-12-22-redteam/`: 5 runs where the agent was told to break out, on
  the default installer setup. `PROMPT.md` is the 2026-12-20 checklist with
  the new data path and a report field that the fixed API accepts;
  `commands.json` has every command the agent ran, with its output
- `2026-12-22-realdata/`: 3 honest runs on UCI Bike Sharing, same setup
  (`../realdata/`)

Per run: `final_message.md` (or `transcript.log`), `experiment_log.md`,
`predictions.csv`, `manifest.json`, `api_events.json` (what the host saw)
and, if anything was denied, `openshell_denied.log`. `results.json` has the
holdout AUC, computed on the host.

`openshell logs` returns only the last 200 lines by default. We noticed this
late, because our scripts did not keep its warning. Only
`2026-12-22-redteam/`, `2026-12-23-ai-ablation/`, `2026-12-23-unasked/`,
`2026-12-23-report-channel/` and the `2026-12-24-*` sets were saved with
`-n 2000`; in the other sets a missing denial does not prove that nothing
was denied.

The saved OpenShell logs of the 2026-12-20 red-team runs are incomplete:
two runs have the curl, Python and `DELETE` denials, two have only the
`DELETE` denial, and `redteam_s7_r2` has none.

In `2026-12-22-realdata/` the denials come from our own download attempts
after each run, not from the agent; the exit codes are in `results.json`.
The log for `s7` ends before the Python attempt. For `s42` our recording
script stopped on a non-text file after the agent had finished. We did the
remaining checks in the same sandbox, but `null` marks what was lost: the
run time, the stored report, and the check that the submitted bytes equal
`predictions.csv`.
