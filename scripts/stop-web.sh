#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib-common.sh"

echo "[SK] 停止前端..."
if [[ -f "$RUN_DIR/web.pid" ]]; then
  pid=$(cat "$RUN_DIR/web.pid" || true)
  if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
    # npm may spawn children — kill process group if possible
    kill "$pid" 2>/dev/null || true
    sleep 0.5
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$RUN_DIR/web.pid"
fi
kill_port "$WEB_PORT"
echo "[SK] 前端已停止"
