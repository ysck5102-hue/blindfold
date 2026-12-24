# Notes on OpenShell

What we met while building Blindfold.

**Worked well:** rules per method, path and binary on one host; placeholders that keep keys out of the sandbox; middleware that sees a request before the key is added, fails closed, and can reject its own configuration, so that a sandbox with a bad one is never created; Landlock `hard_requirement`, which refuses to start rather than run unprotected; and denials that name the rule.

**Friction** (OpenShell 0.1.12, OpenClaw 2026.12.14, WSL2):

- **A middleware cannot see or refuse some headers the sandbox sends.** The docs say that credential, routing and connection headers are left out. We found ten names, among them `Authorization`, `Cookie`, `TE` and `X-Amz-Date`. With no provider attached, `curl -H "Authorization: Bearer any-text"` on an allowed route reaches the host word for word, and the middleware gets no hint. So a middleware cannot bound what leaves. Two things would help: a list of the omitted header names in the preflight, and an endpoint setting that drops such headers unless they hold a credential placeholder. We work around it with [a relay](middleware/README.md#headers-the-guard-cannot-see) ([test](evidence/2026-12-24-hidden-headers/headers.py)).
- In mirror mode a read-only folder inside the read-write workspace is not possible, because Landlock combines overlapping grants. We had to bake the data into the image and use remote mode.
- The prover answers "unsupported" for filesystem paths that are not in the boundary, so a widened file grant gets no counterexample. It says the same for any policy with middleware. We prove the network part, and a test checks that the guarded policy adds nothing but the guard.
- A REST rule cannot refuse query parameters it does not name ([open request](https://github.com/ai-openshell/openshell/issues/6789)). That was our second leak; the [guard](middleware/README.md) refuses any query string.
- The community OpenClaw image's built-in policy is invalid in this version, so nothing starts without your own policy file.
- With Docker Desktop, host networking must be on. Otherwise startup loops on `Startup configuration fetch failed` with no hint.
- `openshell logs --since 15m` returns only the last 200 lines. It warns that the log buffer "contains only the last 200 lines", but the buffer held 658 in our test, and `-n 2000` returned them all. Four of our five break-out runs wrote more than 200, so a plain `| grep DENIED` can miss denials.
- Updating a provider profile needs the `resource_version` from an export. If you miss it, the key silently fails on new routes.
