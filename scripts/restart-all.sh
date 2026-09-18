#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "========================================"
echo "  SK Platform 一键重启"
echo "========================================"
"$DIR/stop-all.sh" || true
sleep 1
"$DIR/start-api.sh"
sleep 1
"$DIR/start-web.sh"
echo
echo "[SK] 重启完成"
echo "  前端: http://127.0.0.1:5173"
echo "  后端: http://127.0.0.1:8000/docs"
