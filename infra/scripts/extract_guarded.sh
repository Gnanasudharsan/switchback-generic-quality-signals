#!/usr/bin/env bash
# Run one extraction set detached from the Claude session, with a disk guard (owner R-029).
# If free space on the data volume falls below MIN_FREE_GB, the run is stopped cleanly (it is
# resumable: finished letters are on disk and every response is cached). The usual cause is macOS
# swap growing while the ~11 GB model is loaded, so the guard then unloads the model and waits up
# to WAIT_MIN minutes for free space to reach MIN_FREE_GB + RESUME_MARGIN_GB before resuming.
# It gives up (exit 3, "exit disk-guard") after MAX_PAUSES pauses or if space does not recover.
# Usage: infra/scripts/extract_guarded.sh dev v1 [limit]
set -o pipefail

# Keep the Mac awake for as long as this script runs, including disk-guard pauses (R-041.A4).
caffeinate -i -w $$ &
SET_NAME="${1:-dev}"; PROMPT="${2:-v1}"; LIMIT="${3:-}"
MIN_FREE_GB="${MIN_FREE_GB:-20}"; RESUME_MARGIN_GB="${RESUME_MARGIN_GB:-5}"
WAIT_MIN="${WAIT_MIN:-30}"; MAX_PAUSES="${MAX_PAUSES:-20}"
MODEL_NAME="qwen3:14b"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT" || exit 1
LOG="${GUARD_LOG:-$ROOT/data/logs/extract_qwen_${SET_NAME}_${PROMPT}.log}"
free_gb() { df -g "$ROOT" | awk 'NR==2 {print $4}'; }
stamp() { date '+%F %T'; }
swap_used() { sysctl -n vm.swapusage | awk '{print $6}'; }
if ! curl -s -o /dev/null http://127.0.0.1:11434/api/tags; then
  nohup ollama serve >> "$ROOT/data/logs/ollama_serve.log" 2>&1 &
  sleep 5
fi
echo "$(stamp) guarded run start (free ${MIN_FREE_GB}+ GB required; now $(free_gb) GB)" >> "$LOG"
pauses=0
while true; do
  uv run switchback extract-letters --set "$SET_NAME" --prompt "$PROMPT" ${LIMIT:+--limit "$LIMIT"} >> "$LOG" 2>&1 &
  RUN_PID=$!
  low=0
  while kill -0 "$RUN_PID" 2>/dev/null; do
    if [[ "$(free_gb)" -lt "$MIN_FREE_GB" ]]; then low=1; break; fi
    sleep 30
  done
  if [[ "$low" -eq 0 ]]; then
    wait "$RUN_PID"; status=$?
    echo "exit $status" >> "$LOG"
    exit "$status"
  fi
  echo "$(stamp) disk guard: free $(free_gb) GB < $MIN_FREE_GB GB (swap used $(swap_used)); pausing run" >> "$LOG"
  kill "$RUN_PID"; wait "$RUN_PID"
  pauses=$((pauses + 1))
  ollama stop "$MODEL_NAME" > /dev/null 2>&1
  waited=0
  while [[ "$(free_gb)" -lt $((MIN_FREE_GB + RESUME_MARGIN_GB)) && "$waited" -lt $((WAIT_MIN * 2)) ]]; do
    sleep 30; waited=$((waited + 1))
  done
  if [[ "$(free_gb)" -lt $((MIN_FREE_GB + RESUME_MARGIN_GB)) || "$pauses" -ge "$MAX_PAUSES" ]]; then
    echo "$(stamp) disk guard: free $(free_gb) GB after $pauses pause(s); stopping" >> "$LOG"
    echo "exit disk-guard" >> "$LOG"; exit 3
  fi
  echo "$(stamp) disk guard: free $(free_gb) GB (swap used $(swap_used)); resuming (pause $pauses)" >> "$LOG"
done
