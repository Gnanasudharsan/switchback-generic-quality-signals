#!/usr/bin/env bash
# Resume warning-letter extraction once a day after the Gemini free-tier quota resets
# (midnight Pacific = 03:00 Eastern), until the set is complete. Owner decision R-025 (B-1 option a).
#
# Usage: infra/scripts/extract_daily.sh [set] [prompt_version]   (defaults: dev v1)
#
# The loop checks the wall clock every 5 minutes instead of sleeping until 03:05, because a
# sleeping Mac pauses `sleep`. If the Mac is asleep at 03:05, the day's run starts at the next
# wake. State lives on disk: the runner's progress file and the date of the last daily run.
# The runner itself keeps the Mac awake while it works (caffeinate -w) and stops cleanly when
# the daily quota is used up.
set -o pipefail

SET_NAME="${1:-dev}"
PROMPT="${2:-v1}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
STAGE="$ROOT/data/staged/extract/$PROMPT"
LAST_RUN_FILE="$STAGE/${SET_NAME}_daily_last_run.txt"
LOG="$ROOT/data/logs/extract_daily_${SET_NAME}_${PROMPT}.log"
RUN_AFTER="0305"  # local time, HHMM

mkdir -p "$STAGE" "$(dirname "$LOG")"
cd "$ROOT" || exit 1
echo "$(date '+%F %T') daily loop started for set=$SET_NAME prompt=$PROMPT (pid $$)" >> "$LOG"

while true; do
  if [[ -f "$STAGE/$SET_NAME.complete" ]]; then
    echo "$(date '+%F %T') $SET_NAME.complete found; loop ends" >> "$LOG"
    exit 0
  fi
  today="$(date +%F)"
  now_hhmm="$(date +%H%M)"
  last="$(cat "$LAST_RUN_FILE" 2>/dev/null || true)"
  if [[ "$now_hhmm" > "$RUN_AFTER" && "$last" != "$today" ]]; then
    echo "$(date '+%F %T') starting daily run" >> "$LOG"
    uv run switchback extract-letters --set "$SET_NAME" --prompt "$PROMPT" >> "$LOG" 2>&1
    status=$?
    echo "$(date '+%F %T') daily run exit $status" >> "$LOG"
    echo "$today" > "$LAST_RUN_FILE"
    if [[ $status -ne 0 ]]; then
      echo "$(date '+%F %T') non-zero exit; loop stops so a person can look" >> "$LOG"
      exit "$status"
    fi
  fi
  sleep 300
done
