#!/bin/sh
# One-machine demo for the video: a relay, N simulated laptops, a baseline run,
# then a race entry with more laptops, checked by the verifier.
# Usage: scripts/demo.sh [rows.jsonl] [model] [laptops-for-baseline] [laptops-for-entry]
# Needs Ollama running with the model pulled. Board: http://127.0.0.1:8765/
cd "$(dirname "$0")/.." || exit 1
ROWS="${1:-data/sample-en.jsonl}"
MODEL="${2:-smollm2:135m}"
N1="${3:-1}"
N2="${4:-3}"
PY="${PYTHON:-python3}"
PORT="${PORT:-8765}"
RELAY="http://127.0.0.1:$PORT"
LOGS="${TMPDIR:-/tmp}/nodc-demo"
mkdir -p "$LOGS" runs
PIDS=""
cleanup() { [ -n "$PIDS" ] && kill $PIDS 2>/dev/null; }
trap cleanup EXIT INT TERM

(cd src && exec "$PY" -m nodc.relay --port "$PORT" --lease 60 --prices ../data/prices.json) >"$LOGS/relay.log" 2>&1 &
PIDS="$PIDS $!"
sleep 1
echo "board: $RELAY/"

start_nodes() {  # $1 = first index, $2 = last index
  i=$1
  while [ "$i" -le "$2" ]; do
    (cd src && exec "$PY" -m nodc.node --relay "$RELAY" --model "$MODEL" --name "laptop-$i") >"$LOGS/node-$i.log" 2>&1 &
    PIDS="$PIDS $!"
    i=$((i + 1))
  done
}

start_nodes 1 "$N1"
sleep 3
echo "baseline with $N1 laptop(s)"
"$PY" src/nodc/batch.py --relay "$RELAY" --rows "$ROWS" --out runs/baseline || exit 1

start_nodes $((N1 + 1)) "$N2"
sleep 3
echo "race entry with $N2 laptops"
"$PY" src/nodc/batch.py --relay "$RELAY" --rows "$ROWS" --out runs/entry || exit 1
"$PY" src/nodc/verify.py runs/baseline runs/entry
echo "leaving the board up for 30 s"
sleep 30
