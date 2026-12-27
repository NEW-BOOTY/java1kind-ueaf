#!/usr/bin/env bash
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
# UEAF start script — no Docker required. Usage: ./deployment/start.sh demo [workdir] | registry | capabilities
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/source"
cmd="${1:-demo}"
case "$cmd" in
  demo) exec python3 -m ueaf demo "${2:-./ueaf-demo-run}" ;;
  *) exec python3 -m ueaf "$@" ;;
esac
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
