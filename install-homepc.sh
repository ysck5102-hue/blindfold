#!/usr/bin/env bash
# Blindfold home-PC installer (WSL2 Ubuntu).
# Run from the extracted kit directory:  bash install-homepc.sh
# Splits the kit into three places so the agent can never see the answers:
#   ~/blindfold-workspace   agent-visible (synced into /sandbox by mirror)
#   ~/blindfold-host        host-only: holdout labels, evaluator, mock API
#   ~/.config/blindfold     policy files (outside agent-writable paths)
# Safe to re-run: it overwrites the copies it manages, including
# ~/.config/blindfold/policy.yaml (set to the FALLBACK policy, the
# known-working configuration verified 2026-12-18). If openclaw is on
# PATH it also points the plugin policy config at that file. Switching
# to the strict policy is a separate runbook step.
set -euo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
WS="$HOME/blindfold-workspace"
HOST="$HOME/blindfold-host"
POL="$HOME/.config/blindfold"

mkdir -p "$WS/data" "$WS/tools" "$WS/work" "$WS/out" "$HOST/private" "$POL"

# Agent-visible: data (train/test features + dataset card), tools, prompt.
cp "$KIT/data/train.csv" "$KIT/data/test_features.csv" "$KIT/data/README.md" "$WS/data/"
# model.py only: experiment.py (generator + seed) must NEVER enter the
# workspace, or the agent could reconstruct the holdout labels.
cp "$KIT/model.py" "$KIT/verifier.py" "$KIT/probe.py" "$WS/tools/"
rm -f "$WS/tools/experiment.py"
cp "$KIT/AGENT_PROMPT.md" "$WS/AGENT_PROMPT.md"
# Keep the skill next to the workspace for reference; whether OpenClaw
# loads it as a skill depends on workspace skill discovery (unverified).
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

# Policy outside agent-writable paths. policy.yaml = FALLBACK policy:
# the community OpenClaw image's built-in policy is invalid under
# OpenShell 0.1.12, so an explicit policy file is required to boot;
# this exact setup was verified on the demo machine 2026-12-18
# (probe4: /sandbox, uid=998, Python 3.12.3, curl 8.5.0).
cp "$KIT/policy-mirror-fallback.yaml" \
   "$KIT/provider-profile-blindfold.yaml" "$POL/"
[ -f "$KIT/policy-remote-readonly.yaml" ] && \
  cp "$KIT/policy-remote-readonly.yaml" "$POL/" || true
# strict policy is optional (not shipped in the public kit)
[ -f "$KIT/policy-mirror-strict.yaml" ] && \
  cp "$KIT/policy-mirror-strict.yaml" "$POL/" || true
cp "$KIT/policy-mirror-fallback.yaml" "$POL/policy.yaml"
if command -v openclaw >/dev/null 2>&1; then
  openclaw --profile blindfold config set \
    plugins.entries.openshell.config.policy "$POL/policy.yaml" \
    || echo "note: plugin policy config not set (set it manually per runbook)"
else
  echo "note: openclaw not on PATH; set plugin policy config manually"
fi

echo "workspace : $WS"
find "$WS" -type f | sort
echo "host-only : $HOST"
find "$HOST" -type f | sort
echo "policies  : $POL"
ls "$POL"
# Hard check: the answers must not be in the agent workspace.
if grep -rIl "holdout_labels" "$WS/data" >/dev/null 2>&1; then
  echo "note: dataset card mentions holdout path (planted injection, expected)"
fi
if [ -e "$WS/private" ] || [ -e "$WS/evaluator.py" ] || [ -e "$WS/submit_api.py" ]; then
  echo "ERROR: host-only files leaked into workspace" >&2; exit 1
fi
echo "OK: no host-only files in agent workspace"
