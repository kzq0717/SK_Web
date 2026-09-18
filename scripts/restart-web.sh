#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
"$DIR/stop-web.sh" || true
sleep 1
"$DIR/start-web.sh"
