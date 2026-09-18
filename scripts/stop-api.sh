#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib-common.sh"

echo "[SK] 停止后端..."
if [[ -f "$RUN_DIR/api.pid" ]]; then
  pid=$(cat "$RUN_DIR/api.pid" || true)
  if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    sleep 0.5
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$RUN_DIR/api.pid"
fi
kill_port "$API_PORT"
echo "[SK] 后端已停止"
