#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# Start the UEAF supervisor as an independent service process (no systemd,
# no Docker required). Usage: ./deployment/supervisor-start.sh [run-dir] [port]
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/source"
RUN_DIR="${1:-./ueaf-supervisor-run}"
PORT="${2:-8791}"
mkdir -p "$RUN_DIR"
if [ -f "$RUN_DIR/supervisor.pid" ] && kill -0 "$(cat "$RUN_DIR/supervisor.pid")" 2>/dev/null; then
  echo "supervisor already running (pid $(cat "$RUN_DIR/supervisor.pid"))" >&2
  exit 1
fi
setsid nohup python3 -m ueaf supervisor serve --run-dir "$RUN_DIR" --port "$PORT" \
  >> "$RUN_DIR/supervisor.log" 2>&1 < /dev/null &
echo "supervisor starting: run-dir=$RUN_DIR port=$PORT (log: $RUN_DIR/supervisor.log)"
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
