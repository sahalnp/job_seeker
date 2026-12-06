#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

{
  echo "=== Nightly Job Run: $(date -u +"%Y-%m-%dT%H:%M:%SZ") ==="
  python3 "$SCRIPT_DIR/job_finder.py"
  python3 "$SCRIPT_DIR/emailer.py" --send --delay 15 --max-send 25 --notify-self
} 2>&1 | tee -a "$SCRIPT_DIR/cron.log"

if command -v notify-send >/dev/null 2>&1; then
  DISPLAY="${DISPLAY:-:0}" \
  DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}" \
  notify-send "Job Emailer Finished" "Check your Gmail or job_emailer/cron.log for the run summary." || true
fi
