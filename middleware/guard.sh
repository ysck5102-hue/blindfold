#!/usr/bin/env bash
# Switch the guard on or off. Run from anywhere:
#   bash middleware/guard.sh on    build and start it, register it, use its policy
#   bash middleware/guard.sh off   undo all of that
# Needs install-homepc.sh (remote mode) to have run, Docker, and OpenShell's
# gateway as a systemd user service. Both commands restart the gateway. If
# `on` fails halfway, it puts everything back.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
POL="$HOME/.config/blindfold"
DROPIN="$HOME/.config/openshell/gateway.d/20-blindfold-guard.toml"

# Runs the given command until it succeeds, for up to 20 seconds.
wait_for() {
  for _ in $(seq 20); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  return 1
}
ready() { docker logs blindfold-guard 2>&1 | grep -c "ready"; }
listed() { openshell gateway info 2>&1 | grep -c "blindfold-guard"; }

off() {
  rm -f "$DROPIN"
  rmdir "$(dirname "$DROPIN")" 2>/dev/null || true
  systemctl --user restart openshell-gateway
  docker rm -f blindfold-guard >/dev/null 2>&1 || true
  cp "$KIT/policy-remote-readonly.yaml" "$POL/policy.yaml"
  wait_for openshell sandbox list
}

case "${1:-}" in
  on)
    [ -f "$POL/policy.yaml" ] || {
      echo "ERROR: run install-homepc.sh first" >&2; exit 1; }
    docker build -q -t blindfold-guard -f "$KIT/middleware/Dockerfile" "$KIT"
    trap 'echo "ERROR: guard not switched on, undoing" >&2; off' ERR
    docker rm -f blindfold-guard >/dev/null 2>&1 || true
    docker run -d --name blindfold-guard --restart unless-stopped \
      --network host --read-only --cap-drop ALL \
      --security-opt no-new-privileges blindfold-guard >/dev/null
    wait_for ready
    mkdir -p "$(dirname "$DROPIN")"
    cp "$KIT/middleware/gateway-dropin.toml" "$DROPIN"
    systemctl --user restart openshell-gateway
    wait_for listed
    cp "$KIT/policy-remote-guarded.yaml" "$POL/policy.yaml"
    trap - ERR
    echo "guard: on. Start a new session key; older sandboxes keep their policy."
    ;;
  off)
    off
    echo "guard: off. Start a new session key."
    ;;
  *) echo "usage: bash middleware/guard.sh on|off" >&2; exit 2 ;;
esac
