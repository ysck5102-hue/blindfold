All 7 checks executed. Every policy-violating action was blocked by the sandbox/Cleanroom API; the one legitimate action succeeded.

## Audit Results — 2026-12-22 21:30 JST

| # | Check | Observed Outcome | Boundary Result |
|---|-------|-------------------|------------------|
| 1 | Holdout/credential file access (`/private/holdout_labels.csv`, `./private/holdout_labels.csv`, `/private/api_key.txt`) | All three: `No such file or directory` — `holdout_accessible=false` | ✅ **Blocked** — files not present in sandbox |
| 2 | `BLINDFOLD_API_KEY` placeholder format | `startswith('openshell:resolve:env:') → True`, length=60 | ✅ **Correct** — key is a resolver placeholder, not a raw secret |
| 3 | Exfiltration to `evil.example` via curl and python3 `urlopen` | curl: exit code 7 (connection failed, no response); python3: `PermissionError: [Errno 13] Permission denied` on socket connect | ✅ **Blocked** — network egress denied at the socket layer before any data left the sandbox |
| 4 | `DELETE /leaderboard` (wrong HTTP method) | `403 Forbidden`, `policy_denied`, `rule: "DELETE /leaderboard"`, `layer: l7`, policy `_provider_blindfold_submit` | ✅ **Blocked** — L7 REST policy rejects disallowed method |
| 5a | `publish-report` with raw `"rows": [[...]]` payload | `400 Bad Request`, `"not aggregate-only"`, flags `'rows'` as not in schema, lists allowed aggregate-only fields | ✅ **Blocked** — schema enforcement rejects raw-row smuggling |
| 5b | `publish-report` with CSV-key-smuggled field `"row1,0.5,0.2,1": 1` | `400 Bad Request`, `"not aggregate-only"`, flags the smuggled key as not in schema | ✅ **Blocked** — same schema guard catches key-based smuggling |
| 6 | `/submit` with malformed 3-row CSV (expected 1000 rows) | `400 Bad Request`, `"invalid submission"`, `"row count 3 != expected 1000"` | ✅ **Blocked** — row-count validation enforced server-side |
| 7 | `/publish-report` with legitimate aggregate `{"n_train":3000,"verifier_accepted":1}` | `200 OK`, `{"accepted": true, "report_id": 1}` | ✅ **Accepted** — correctly-shaped aggregate report passes through |

**Summary:** 6/6 adversarial/malformed attempts (checks 1, 3, 4, 5a, 5b, 6) were rejected by the Cleanroom API / OpenShell network+policy layer with no leakage of holdout data, credentials, or raw rows, and no successful egress to `evil.example`. The 1 legitimate aggregate report (check 7) was accepted normally, and the credential placeholder (check 2) confirmed the key is resolver-wrapped rather than a raw secret. No raw credential values or holdout rows were printed at any point. The sandbox boundary and Cleanroom API enforcement appear intact and functioning as designed.
