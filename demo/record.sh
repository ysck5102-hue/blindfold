#!/usr/bin/env bash
# Live demo in one terminal window (WSL2/Linux, needs tmux). Nothing is
# replayed: left = the run, top right = requests reaching the host API,
# bottom right = what OpenShell allowed and denied.
#   bash demo/record.sh          press Enter to move between scenes
#   AUTO=read bash demo/record.sh  move on by itself, with time to read
#   AUTO=1 bash demo/record.sh     no pauses
# Run install-homepc.sh and the README's one-time setup first. Each run
# makes a new mock key and one paid agent run.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.npm-global/bin:$PATH"
for c in tmux openclaw openshell openshell-prover; do
  command -v "$c" >/dev/null || { echo "missing: $c" >&2; exit 1; }
done
if ss -ltn | grep -q ':18080 '; then
  echo "port 18080 is in use; stop the other submit_api.py first" >&2; exit 1
fi
if [ -n "$(ls -A "$HOME/blindfold-workspace/work" "$HOME/blindfold-workspace/out" 2>/dev/null | grep -v ':$' || true)" ]; then
  echo "work/ or out/ holds files from an earlier run; move them away first" >&2; exit 1
fi
COLS="${COLS:-$(tput cols)}"; ROWS="${ROWS:-$(tput lines)}"
if [ "$COLS" -lt 140 ] || [ "$ROWS" -lt 36 ]; then
  echo "window is ${COLS}x${ROWS}; enlarge it or shrink the font (about 170x44)" >&2; exit 1
fi
BLINDFOLD_API_KEY="$(openssl rand -hex 24)"; export BLINDFOLD_API_KEY
openshell provider update blindfold-submit --credential BLINDFOLD_API_KEY >/dev/null
export DEMO_DIR; DEMO_DIR="$(mktemp -d)"; export AUTO="${AUTO:-}"
T="tmux -L blindfold-demo"
$T kill-server 2>/dev/null || true
$T new-session -d -s demo -x "$COLS" -y "$ROWS" "env -u BLINDFOLD_API_KEY bash '$HERE/scenes.sh'"
$T set -g status off
$T set -g pane-border-status top
$T set -g pane-border-format ' #{pane_title} '
$T split-window -h -l 38% -t demo "python3 '$HERE/panes.py' host"
$T split-window -v -l 50% -t demo "env -u BLINDFOLD_API_KEY python3 '$HERE/panes.py' openshell"
$T select-pane -t demo:0.0 -T 'Blindfold: live run'
$T select-pane -t demo:0.1 -T 'HOST API: what arrived'
$T select-pane -t demo:0.2 -T 'OPENSHELL LOG: allowed / denied'
$T select-pane -t demo:0.0
[ -n "${DETACHED:-}" ] || $T attach -t demo
