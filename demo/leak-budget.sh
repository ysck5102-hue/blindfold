#!/usr/bin/env bash
# See the leak budget work on your own OpenShell. No model, no API key, and
# Blindfold need not be installed; the agent's requests are replayed.
#   bash demo/leak-budget.sh
# Needs Docker, Python 3 and OpenShell 0.1.12 with its gateway running as a
# systemd user service (the installer's default on Linux and WSL2).
# The gateway restarts when the guard is added and again when it is removed.
# Everything the demo starts is removed at the end; the two images stay.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$HOME/.local/bin:$PATH"
for c in docker python3 openshell; do
  command -v "$c" >/dev/null || { echo "missing: $c" >&2; exit 1; }
done
if ss -ltn | grep -qE ':1808[01] '; then
  echo "ports 18080 and 18081 must be free for the demo's carrier" >&2; exit 1
fi
if openshell gateway info 2>&1 | grep -q "blindfold-guard"; then
  echo "The guard is on already, so it stays on."
else
  echo "Adding the guard to your OpenShell gateway (it restarts) ..."
  trap 'bash "$KIT/middleware/guard.sh" unregister' EXIT
  bash "$KIT/middleware/guard.sh" register
fi
docker build -q -t blindfold-leak-budget -f "$KIT/demo/Dockerfile" \
  "$KIT/ablation/carrier" >/dev/null
python3 "$KIT/demo/leak_budget.py"
