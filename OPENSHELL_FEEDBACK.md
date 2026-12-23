# Notes on OpenShell

What we met while building Blindfold.

**Worked well:** rules per method, path and binary on one host; placeholders that keep keys out of the sandbox; middleware that sees a request before the key is added, fails closed, and can reject its own configuration, so that a sandbox with a bad one is never created; Landlock `hard_requirement`, which refuses to start rather than run unprotected; and denials that name the rule.

**Friction** (OpenShell 0.1.12, OpenClaw 2026.12.14, WSL2):

- In mirror mode a read-only folder inside the read-write workspace is not possible, because Landlock combines overlapping grants. We had to bake the data into the image and use remote mode.
- The prover answers "unsupported" for filesystem paths that are not in the boundary, so a widened file grant gets no counterexample. It says the same for any policy with middleware. We prove the network part, and a test checks that the guarded policy adds nothing but the guard.
- A REST rule cannot refuse query parameters it does not name ([open request](https://github.com/ai-openshell/openshell/issues/6789)). That was our second leak; the [guard](middleware/README.md) refuses any query string.
- The community OpenClaw image's built-in policy is invalid in this version, so nothing starts without your own policy file.
- With Docker Desktop, host networking must be on. Otherwise startup loops on `Startup configuration fetch failed` with no hint.
- `openshell logs --since 15m` returns only the last 200 lines. It warns that the log buffer "contains only the last 200 lines", but the buffer held 658 in our test, and `-n 2000` returned them all. Four of our five break-out runs wrote more than 200, so a plain `| grep DENIED` can miss denials.
- Updating a provider profile needs the `resource_version` from an export. If you miss it, the key silently fails on new routes.
