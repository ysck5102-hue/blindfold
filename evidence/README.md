# Evidence

Selected records of the runs behind the numbers in the README and the DEV
post. Home directories and user names are replaced; nothing else in the
kept files is edited. Session configs and raw model traces are left out.

- `2026-12-20-honest/`, `2026-12-20-redteam/`: 9 honest runs and 5 runs
  where the agent was told to break out, on the API as it was before the
  2026-12-22 fix
- `2026-12-22-report-channel/`: the bulk leak through `/publish-report`
  against the old and the fixed host API, from inside the sandbox
- `2026-12-22-ablation/`: the attack script under both policies, with the
  live policies (`../ablation/` has the files)
- `2026-12-22-honest-mirror/`: 9 honest runs on the fixed API
- `2026-12-22-honest-remote/`: 3 honest runs with the default installer
  setup, read-only data
- `2026-12-22-realdata/`: 3 honest runs on UCI Bike Sharing, same setup
  (`../realdata/`)

Per run: `final_message.md` (or `transcript.log`), `experiment_log.md`,
`predictions.csv`, `manifest.json`, `api_events.json` (what the host saw)
and, if anything was denied, `openshell_denied.log`. `results.json` has the
holdout AUC, computed on the host.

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
