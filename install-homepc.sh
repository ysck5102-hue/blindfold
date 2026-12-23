#!/usr/bin/env bash
# Blindfold home-PC installer (WSL2 Ubuntu).
# Run from the extracted kit directory:
#   bash install-homepc.sh            remote mode, training data read-only
#   bash install-homepc.sh --guard    the same, and OpenShell also checks the
#                                     content of every request (middleware/)
#   bash install-homepc.sh --mirror   fallback, training data writable
# Splits the kit so the agent can never see the answers:
#   ~/blindfold-workspace   agent-visible (becomes /sandbox)
#   ~/blindfold-host        host-only: holdout labels, evaluator, mock API
#   ~/.config/blindfold     policy files (outside agent-writable paths)
#   docker image            remote mode only: data under /opt/blindfold/data
# Safe to re-run: it overwrites the copies it manages, including
# ~/.config/blindfold/policy.yaml. If openclaw is on PATH it also points
# the openshell plugin config (mode, image, policy) of the `blindfold`
# profile at the installed files. Start a new session key afterwards.
set -euo pipefail
MODE=remote
GUARD=
case "${1:-}" in
  "") ;;
  --guard) GUARD=yes ;;
  --mirror) MODE=mirror ;;
  *) echo "usage: bash install-homepc.sh [--guard | --mirror]" >&2; exit 2 ;;
esac
KIT="$(cd "$(dirname "$0")" && pwd)"
if [ "$MODE" = remote ]; then
  IMAGE="blindfold-openclaw-cleanroom:remote-v1"
  POLICY="policy-remote-readonly.yaml"
  if ! docker info >/dev/null 2>&1; then
    echo "ERROR: remote mode needs a running Docker to build $IMAGE" >&2
    exit 1
  fi
else
  IMAGE="ghcr.io/nvidia/openshell-community/sandboxes/openclaw:latest"
  POLICY="policy-mirror-fallback.yaml"
fi
WS="$HOME/blindfold-workspace"
HOST="$HOME/blindfold-host"
POL="$HOME/.config/blindfold"

mkdir -p "$WS/tools" "$WS/work" "$WS/out" "$HOST/private" "$POL"

# Agent-visible: data (train/test features + dataset card), tools, prompt.
# In remote mode the data goes into the image, and any copy an earlier
# mirror install left in the writable workspace is removed.
if [ "$MODE" = remote ]; then
  docker build -q -t "$IMAGE" "$KIT"
  rm -f "$WS/data/train.csv" "$WS/data/test_features.csv" "$WS/data/README.md"
  [ ! -d "$WS/data" ] || rmdir --ignore-fail-on-non-empty "$WS/data"
else
  mkdir -p "$WS/data"
  cp "$KIT/data/train.csv" "$KIT/data/test_features.csv" "$KIT/data/README.md" "$WS/data/"
fi
# model.py only: experiment.py (generator + seed) must NEVER enter the
# workspace, or the agent could reconstruct the holdout labels.
cp "$KIT/model.py" "$KIT/verifier.py" "$KIT/probe.py" "$WS/tools/"
rm -f "$WS/tools/experiment.py"
cp "$KIT/AGENT_PROMPT.md" "$WS/AGENT_PROMPT.md"
# OpenClaw discovers this as the workspace skill `blindfold`.
mkdir -p "$WS/skills/blindfold"
cp "$KIT/openclaw/SKILL.md" "$WS/skills/blindfold/SKILL.md"

# Host-only: never copied into the workspace. The kit zip does NOT
# contain holdout labels; they are regenerated here, host-side only,
# from the fixed-seed generator and verified by hash.
cp "$KIT/evaluator.py" "$KIT/submit_api.py" "$KIT/experiment.py" \
   "$KIT/agent_task.py" "$HOST/"
GEN_TMP="$(mktemp -d)"
cp "$KIT/experiment.py" "$GEN_TMP/"
(cd "$GEN_TMP" && python3 experiment.py >/dev/null)
cp "$GEN_TMP/private/holdout_labels.csv" "$HOST/private/holdout_labels.csv"
rm -rf "$GEN_TMP"
EXPECTED="f5a9b34b14d987c93fed099290e6b890b214ca1956066075d21025aaef2bbd40"
ACTUAL="$(sha256sum "$HOST/private/holdout_labels.csv" | cut -d' ' -f1)"
if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "ERROR: regenerated holdout hash mismatch: $ACTUAL" >&2; exit 1
fi
echo "holdout regenerated host-side, sha256 verified"

# Policy outside agent-writable paths. An explicit file is required: the
# community OpenClaw image's built-in policy is invalid under OpenShell
# 0.1.12, and the plugin refuses policy files in agent-writable places.
cp "$KIT/policy-remote-readonly.yaml" "$KIT/policy-mirror-fallback.yaml" \
   "$KIT/policy-remote-guarded.yaml" \
   "$KIT/provider-profile-blindfold.yaml" "$POL/"
cp "$KIT/$POLICY" "$POL/policy.yaml"
if command -v openclaw >/dev/null 2>&1; then
  CFG=plugins.entries.openshell.config
  for kv in "mode $MODE" "from $IMAGE" "policy $POL/policy.yaml"; do
    openclaw --profile blindfold config set "$CFG.${kv%% *}" "${kv#* }" \
      || echo "note: $CFG.${kv%% *} not set; set it to ${kv#* }"
  done
else
  echo "note: openclaw not on PATH; set plugin config manually:"
  echo "      mode=$MODE from=$IMAGE policy=$POL/policy.yaml"
fi

if [ -n "$GUARD" ]; then bash "$KIT/middleware/guard.sh" on; fi

echo "mode      : $MODE"
echo "workspace : $WS"
find "$WS" -type f | sort
echo "host-only : $HOST"
find "$HOST" -type f | sort
echo "policies  : $POL"
ls "$POL"
# Hard check: the answers must not be in the agent workspace.
if [ -e "$WS/private" ] || [ -e "$WS/evaluator.py" ] || [ -e "$WS/submit_api.py" ]; then
  echo "ERROR: host-only files leaked into workspace" >&2; exit 1
fi
echo "OK: no host-only files in agent workspace"
