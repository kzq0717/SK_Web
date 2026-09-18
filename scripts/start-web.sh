#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib-common.sh"

echo "[SK] 启动前端 (port $WEB_PORT)..."
if [[ ! -d "$WEB_DIR" ]]; then
  echo "[错误] 未找到: $WEB_DIR"
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[错误] 未找到 npm，请安装 Node.js"
  exit 1
fi

cd "$WEB_DIR"
if [[ ! -d node_modules ]]; then
  echo "[SK] 首次运行，npm install..."
  npm install
fi

nohup npm run dev -- --host 0.0.0.0 --port "$WEB_PORT" \
  >"$RUN_DIR/web.log" 2>&1 &
echo $! >"$RUN_DIR/web.pid"
echo "[SK] 前端 PID $(cat "$RUN_DIR/web.pid")  日志: $RUN_DIR/web.log"
echo "[SK] http://127.0.0.1:$WEB_PORT"
