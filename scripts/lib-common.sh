#!/usr/bin/env bash
# Shared env for shell scripts. Source from other scripts.
SK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$SK_ROOT/apps/api"
WEB_DIR="$SK_ROOT/apps/web"
RUN_DIR="$SK_ROOT/scripts/.run"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-5173}"
mkdir -p "$RUN_DIR"

kill_port() {
  local port="$1"
  local pids
  if command -v lsof >/dev/null 2>&1; then
    pids=$(lsof -ti:"$port" 2>/dev/null || true)
  elif command -v fuser >/dev/null 2>&1; then
    fuser -k "${port}/tcp" 2>/dev/null || true
    return 0
  else
    pids=$(ss -lptn "sport = :$port" 2>/dev/null | grep -oP 'pid=\K[0-9]+' || true)
  fi
  if [[ -n "${pids:-}" ]]; then
    echo "[SK] kill port $port -> $pids"
    kill $pids 2>/dev/null || true
    sleep 0.5
    kill -9 $pids 2>/dev/null || true
  fi
}
