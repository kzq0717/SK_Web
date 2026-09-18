#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "========================================"
echo "  SK Platform 一键停止"
echo "========================================"
"$DIR/stop-web.sh" || true
"$DIR/stop-api.sh" || true
echo "[SK] 前后端均已停止"
