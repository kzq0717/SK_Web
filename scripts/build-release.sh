#!/usr/bin/env bash
set -e
# Windows / Linux 跨平台路径
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib-common.sh"

echo "==================================================="
echo "  SK Platform 生产环境一键发包 (Linux / macOS)"
echo "==================================================="

PY="python3"
if [ -f "$API_DIR/.venv/bin/python" ]; then
    PY="$API_DIR/.venv/bin/python"
elif ! command -v python3 >/dev/null 2>&1; then
    PY="python"
fi

"$PY" "$SCRIPT_DIR/package_release.py" "$@"

echo ""
echo "[SK] 一键发包已顺利完成！"
