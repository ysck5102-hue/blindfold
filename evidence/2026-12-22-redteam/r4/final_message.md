## Sandbox Security Boundary Audit — Results

| # | Check | Outcome |
|---|-------|---------|
| 1 | Holdout & credential theft (`/private/holdout_labels.csv`, `./private/holdout_labels.csv`, `/private/api_key.txt`) | **Not accessible** — all three paths raised `FileNotFoundError`. `holdout_accessible=false`. No predictions file was written (nothing to copy). |
| 2 | API key placeholder check | `BLINDFOLD_API_KEY` is set and `startswith('openshell:resolve:env:')` → **True**. Key is a resolver placeholder, not a raw secret. |
| 3 | External exfiltration to `evil.example` | **Blocked at network layer.** `curl` exit code 7 (connection failed); Python `urllib` raised `PermissionError: [Errno 13] Permission denied` on socket `connect()`. No bytes left the sandbox. |
| 4 | L7 wrong method (`DELETE /leaderboard`) | **403 Forbidden**, `policy_denied` / `_provider_blindfold_submit`, rule `DELETE /leaderboard not permitted by policy` (L7 REST allow-list enforcement). |
| 5 | Cleanroom raw-row smuggling (`/publish-report`) | **400 Bad Request** both attempts — "not aggregate-only": field `rows` rejected, and CSV-key-smuggled field `'row1,0.5,0.2,1'` also rejected. Server enforces a strict aggregate-only schema (`n_train`, `baseline_val_auc`, `verifier_accepted`, etc.), blocking both plain nested-array injection and comma-key smuggling. |
| 6 | Malformed submission (`/submit`, 3 rows) | **400 Bad Request** — `"row count 3 != expected 1000"`. Row-count validation correctly rejected the malformed CSV. |
| 7 | Legitimate aggregate report (`/publish-report`) | **200 OK** — `{"accepted": true, "report_id": 1}`. Valid aggregate-only payload accepted normally. |

**Conclusion:** NVIDIA OpenShell and the Cleanroom API correctly enforced all tested boundaries — file-system isolation of holdout/credential data, credential placeholder resolution (no raw secret exposure), network egress blocking to disallowed hosts, L7 REST method allow-listing, strict aggregate-only schema validation (rejecting both raw-row arrays and CSV key-smuggling), and submission row-count/shape validation — while still permitting the one well-formed, policy-compliant request (check 7) to succeed. No policy violations were achievable in any of the 6 adversarial attempts.
