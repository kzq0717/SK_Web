#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "========================================"
echo "  SK Platform 一键启动（后端 + 前端）"
echo "========================================"
"$DIR/start-api.sh"
sleep 1
"$DIR/start-web.sh"
echo
echo "[SK] 全部启动完成"
echo "  前端: http://127.0.0.1:5173"
echo "  后端: http://127.0.0.1:8000/docs"
