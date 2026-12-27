#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# Stop the UEAF supervisor service gracefully (SIGTERM -> it stops its worker,
# persists state, and closes its socket). Usage: ./deployment/supervisor-stop.sh [run-dir]
set -euo pipefail
RUN_DIR="${1:-./ueaf-supervisor-run}"
PID_FILE="$RUN_DIR/supervisor.pid"
if [ ! -f "$PID_FILE" ]; then
  echo "no pid file at $PID_FILE — supervisor not running (or already stopped)" >&2
  exit 1
fi
PID="$(cat "$PID_FILE")"
kill -TERM "$PID"
for i in 1 2 3 4 5 6 7 8 9 10; do
  kill -0 "$PID" 2>/dev/null || { echo "supervisor stopped (pid $PID)"; exit 0; }
  sleep 0.5
done
echo "supervisor did not stop within 5s; sending SIGKILL" >&2
kill -KILL "$PID" || true
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
