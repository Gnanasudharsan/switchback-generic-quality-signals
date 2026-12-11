#!/usr/bin/env bash
# Run one extraction set detached from the Claude session, with a disk guard (owner R-029):
# if free space on the data volume falls below MIN_FREE_GB (swap and outputs both write to it),
# the run is stopped cleanly; it is resumable with the same command.
# Usage: infra/scripts/extract_guarded.sh dev v1 [limit]
set -o pipefail
SET_NAME="${1:-dev}"; PROMPT="${2:-v1}"; LIMIT="${3:-}"; MIN_FREE_GB="${MIN_FREE_GB:-20}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT" || exit 1
LOG="$ROOT/data/logs/extract_qwen_${SET_NAME}_${PROMPT}.log"
free_gb() { df -g "$ROOT" | awk 'NR==2 {print $4}'; }
if ! curl -s -o /dev/null http://127.0.0.1:11434/api/tags; then
  nohup ollama serve >> "$ROOT/data/logs/ollama_serve.log" 2>&1 &
  sleep 5
fi
echo "$(date '+%F %T') guarded run start (free ${MIN_FREE_GB}+ GB required; now $(free_gb) GB)" >> "$LOG"
uv run switchback extract-letters --set "$SET_NAME" --prompt "$PROMPT" ${LIMIT:+--limit "$LIMIT"} >> "$LOG" 2>&1 &
RUN_PID=$!
while kill -0 "$RUN_PID" 2>/dev/null; do
  if [[ "$(free_gb)" -lt "$MIN_FREE_GB" ]]; then
    echo "$(date '+%F %T') disk guard: free $(free_gb) GB < $MIN_FREE_GB GB; stopping run" >> "$LOG"
    kill "$RUN_PID"; wait "$RUN_PID"; echo "exit disk-guard" >> "$LOG"; exit 3
  fi
  sleep 30
done
wait "$RUN_PID"; status=$?
echo "exit $status" >> "$LOG"
exit "$status"
