#!/usr/bin/env bash
# Switch the guard on or off. Run from anywhere:
#   bash middleware/guard.sh on    build and start it, register it, use its policy
#   bash middleware/guard.sh off   undo all of that
#   bash middleware/guard.sh register     the same without touching a policy,
#   bash middleware/guard.sh unregister   for use with your own sandboxes
# Needs Docker, and OpenShell's gateway as a systemd user service; `on` also
# needs install-homepc.sh (remote mode) to have run. Every command restarts
# the gateway. If `on` or `register` fails halfway, it puts everything back.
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

unregister() {
  rm -f "$DROPIN"
  rmdir "$(dirname "$DROPIN")" 2>/dev/null || true
  systemctl --user restart openshell-gateway
  docker rm -f blindfold-guard >/dev/null 2>&1 || true
  wait_for openshell sandbox list
}

off() {
  cp "$KIT/policy-remote-readonly.yaml" "$POL/policy.yaml"
  unregister
}

build() {
  docker build -q -t blindfold-guard -f "$KIT/middleware/Dockerfile" "$KIT" >/dev/null
}

register() {
  docker rm -f blindfold-guard >/dev/null 2>&1 || true
  docker run -d --name blindfold-guard --restart unless-stopped \
    --network host --read-only --cap-drop ALL \
    --security-opt no-new-privileges blindfold-guard >/dev/null
  wait_for ready
  mkdir -p "$(dirname "$DROPIN")"
  cp "$KIT/middleware/gateway-dropin.toml" "$DROPIN"
  systemctl --user restart openshell-gateway
  wait_for listed
}

case "${1:-}" in
  on)
    [ -f "$POL/policy.yaml" ] || {
      echo "ERROR: run install-homepc.sh first" >&2; exit 1; }
    build
    set -E; trap 'echo "ERROR: guard not switched on, undoing" >&2; off' ERR
    register
    cp "$KIT/policy-remote-guarded.yaml" "$POL/policy.yaml"
    trap - ERR
    echo "guard: on. Start a new session key; older sandboxes keep their policy."
    ;;
  off)
    off
    echo "guard: off. Start a new session key."
    ;;
  register)
    build
    set -E; trap 'echo "ERROR: guard not registered, undoing" >&2; unregister' ERR
    register
    trap - ERR
    echo "guard: registered. Name it under network_middlewares in your policy."
    ;;
  unregister)
    unregister
    echo "guard: removed from the gateway."
    ;;
  *) echo "usage: bash middleware/guard.sh on|off|register|unregister" >&2
     exit 2 ;;
esac
