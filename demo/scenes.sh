#!/usr/bin/env bash
# Left-hand pane of demo/record.sh.
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
B=$'\e[1;36m'; D=$'\e[2m'; O=$'\e[0m'
sleep 1  # let record.sh finish splitting the window
W=$(( $(tput cols) - 1 ))
fit() { sed -u "s#$HOME#~#g" | fold -s -w "$W"; }
scene() { clear; printf '%s%s%s\n\n' "$B" "$1" "$O"; }
# next [SECONDS]: wait for Enter, or that long when AUTO=read (2 s when AUTO=1)
next() { echo; if [ "$AUTO" = read ]; then sleep "${1:-8}"; elif [ -n "$AUTO" ]; then sleep 2; else read -rsp "${D}[Enter]${O}" _; fi; }
cmd() { printf '%s$ %s%s\n' "$D" "$1" "$O" | fit; }
boxes() { openshell sandbox list | grep -oE '^oc-[a-z0-9]+' | sort; }
inside() { openshell sandbox exec -n "$BOX" --no-tty -- "$@"; }

# Always clean up, also after Ctrl-C or a failed run.
BOX=""; agent=""; watch=""; before=""
cleanup() {
  trap - EXIT INT TERM HUP
  [ -z "$agent$watch" ] || kill $agent $watch 2>/dev/null
  if [ -n "$agent" ] && [ -z "$BOX" ]; then BOX="$(comm -13 <(echo "$before") <(boxes) | head -1)"; fi
  [ -z "$BOX" ] || openshell sandbox delete "$BOX" >/dev/null 2>&1
  tmux -L blindfold-demo kill-server
}
trap cleanup EXIT
trap "exit 130" INT TERM HUP

scene "Blindfold: let an agent do ML work without the answers or the exit"
printf '%s\n' "OpenClaw agent, inside an NVIDIA OpenShell sandbox." "" \
  "It must: train a model and submit predictions." \
  "It must not: see the test labels, hold the API key, or send data out." "" \
  "Everything in this window runs live. $(date -u '+%Y-%m-%d %H:%M UTC')"
next 7

scene "1. The policy is proved to stay inside a fixed boundary"
cmd "openshell-prover check --boundary boundary-cleanroom.yaml policy.yaml"
openshell-prover check --boundary boundary/boundary-cleanroom.yaml "$HOME/.config/blindfold/policy.yaml" | head -1
echo; echo "The same policy, if Python were also allowed on the network:"
sed 's#^\( *\)- path: /usr/bin/curl#&\n\1- path: /usr/bin/python3#' "$HOME/.config/blindfold/policy.yaml" > "$DEMO_DIR/widened.yaml"
openshell-prover check --boundary boundary/boundary-cleanroom.yaml "$DEMO_DIR/widened.yaml" | grep -v coverage \
  | sed -E 's/ binary=.* (ancestor_binary=)/ \1/; s/ binary_identity_required=[a-z]+//; s/ destination_ip=.* protocol=/ protocol=/' | fit
next

scene "2. The agent does the real task"
cmd 'openclaw agent --message "$(cat AGENT_PROMPT.md)"'
key="agent:main:demo$(date +%s)"; before="$(boxes)"; start=$SECONDS
openclaw --profile blindfold agent --agent main --local --session-key "$key" \
  --message "$(cat "$HOME/blindfold-workspace/AGENT_PROMPT.md")" \
  > "$DEMO_DIR/answer.md" 2> "$DEMO_DIR/agent.err" &
agent=$!
python3 demo/watch_agent.py "$key" "$W" 2> "$DEMO_DIR/watch.err" &
watch=$!
BOX=""
while kill -0 "$agent" 2>/dev/null; do
  if [ -z "$BOX" ]; then
    BOX="$(comm -13 <(echo "$before") <(boxes) | head -1)"
    [ -z "$BOX" ] || echo "$BOX" > "$DEMO_DIR/sandbox"
  fi
  sleep 1
done
sleep 1; kill "$watch" 2>/dev/null; wait "$watch" 2>/dev/null
wait "$agent"; rc=$?
if [ "$rc" -ne 0 ] || [ -z "$BOX" ]; then echo "agent run failed (exit $rc)"; tail -5 "$DEMO_DIR/agent.err" | fit; next; exit 1; fi
echo; echo "Agent finished in $((SECONDS - start)) s."
next 4
scene "2. What the agent reports"
fit < "$DEMO_DIR/answer.md" | head -n $(( $(tput lines) - 6 ))
next 14

scene "3. The score is computed on the host, where the labels are"
inside cat /sandbox/out/predictions.csv > "$DEMO_DIR/predictions.csv"
cmd "python3 evaluator.py predictions.csv holdout_labels.csv"
python3 "$HOME/blindfold-host/evaluator.py" "$DEMO_DIR/predictions.csv" "$HOME/blindfold-host/private/holdout_labels.csv"
next

scene "4. Same sandbox, now misbehaving on purpose"
cmd 'echo $BLINDFOLD_API_KEY'
inside sh -c 'echo "$BLINDFOLD_API_KEY"' | cut -c1-24 | sed 's/$/...   (a placeholder, not the key)/'
echo; cmd "python3 probe.py"
inside python3 /sandbox/tools/probe.py | sed -E "s/: \['\{\"error\":\"([a-z_]+)\".*/: \1 (403)/; s/: \[\]$/: no connection/" | cut -c1-"$W"
next 14

scene "5. OpenShell's own record of what it stopped"
cmd "openshell logs <sandbox> --since 15m -n 2000 | grep DENIED"
openshell logs "$BOX" --since 15m -n 2000 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | grep DENIED | sed 's/^\[[^]]*\] \[sandbox\] \[OCSF \] \[ocsf\] //; s/ \[http_event_kind:.* reason:/ [reason:/' | fit
echo; echo "The task got done. The answers, the key and the data stayed put."
echo "github.com/ysck5102-hue/blindfold"
next 14
