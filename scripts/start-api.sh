#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib-common.sh"

echo "[SK] 启动后端 API (port $API_PORT)..."
if [[ ! -d "$API_DIR" ]]; then
  echo "[错误] 未找到: $API_DIR"
  exit 1
fi

if [[ -x "$API_DIR/.venv/bin/python" ]]; then
  PY="$API_DIR/.venv/bin/python"
else
  PY="${PYTHON:-python3}"
fi

if [[ ! -f "$API_DIR/.env" && -f "$API_DIR/.env.example" ]]; then
  echo "[SK] 复制 .env.example -> .env"
  cp "$API_DIR/.env.example" "$API_DIR/.env"
fi

cd "$API_DIR"
nohup "$PY" -m uvicorn app.main:app --reload --host 0.0.0.0 --port "$API_PORT" \
  >"$RUN_DIR/api.log" 2>&1 &
echo $! >"$RUN_DIR/api.pid"
echo "[SK] 后端 PID $(cat "$RUN_DIR/api.pid")  日志: $RUN_DIR/api.log"
echo "[SK] http://127.0.0.1:$API_PORT/docs"
