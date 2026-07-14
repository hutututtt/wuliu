#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_DIR="$PROJECT_ROOT/.run"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"

info() {
  printf '[物流关闭] %s\n' "$1"
}

warn() {
  printf '[物流关闭][WARN] %s\n' "$1" >&2
}

pid_alive() {
  local pid="${1:-}"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

read_pid() {
  local file="$1"
  if [ -f "$file" ]; then
    tr -d '[:space:]' < "$file"
  fi
}

kill_tree() {
  local pid="$1"
  local child

  if ! pid_alive "$pid"; then
    return 0
  fi

  for child in $(pgrep -P "$pid" 2>/dev/null || true); do
    kill_tree "$child"
  done

  kill "$pid" 2>/dev/null || true
}

force_kill_tree() {
  local pid="$1"
  local child

  if ! pid_alive "$pid"; then
    return 0
  fi

  for child in $(pgrep -P "$pid" 2>/dev/null || true); do
    force_kill_tree "$child"
  done

  kill -9 "$pid" 2>/dev/null || true
}

stop_pid_file() {
  local name="$1"
  local file="$2"
  local pid

  pid="$(read_pid "$file" || true)"
  if [ -z "$pid" ]; then
    return 1
  fi

  if ! pid_alive "$pid"; then
    info "$name PID 已不存在：$pid"
    rm -f "$file"
    return 0
  fi

  info "关闭 $name，PID：$pid"
  kill_tree "$pid"

  for _ in $(seq 1 20); do
    if ! pid_alive "$pid"; then
      rm -f "$file"
      info "$name 已关闭"
      return 0
    fi
    sleep 0.3
  done

  warn "$name 未在预期时间退出，强制关闭：$pid"
  force_kill_tree "$pid"
  rm -f "$file"
  return 0
}

safe_stop_port() {
  local name="$1"
  local port="$2"
  local expected_pattern="$3"
  local pid
  local command_line
  local stopped=1

  for pid in $(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true); do
    command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    if printf '%s' "$command_line" | grep -E "$expected_pattern" >/dev/null 2>&1; then
      info "按端口关闭 $name：:$port PID=$pid"
      kill_tree "$pid"
      stopped=0
    else
      warn "端口 :$port 被非预期进程占用，跳过：PID=$pid CMD=$command_line"
    fi
  done

  return "$stopped"
}

backend_stopped=1
frontend_stopped=1

stop_pid_file "后端" "$BACKEND_PID_FILE" && backend_stopped=0 || true
stop_pid_file "前端" "$FRONTEND_PID_FILE" && frontend_stopped=0 || true

if [ "$backend_stopped" -ne 0 ]; then
  safe_stop_port "后端" "$BACKEND_PORT" 'uvicorn|app\.main|python.*8000' && backend_stopped=0 || true
fi

if [ "$frontend_stopped" -ne 0 ]; then
  safe_stop_port "前端" "$FRONTEND_PORT" 'vite|node.*vite|node.*5173' && frontend_stopped=0 || true
fi

if [ "$backend_stopped" -ne 0 ]; then
  info "没有发现需要关闭的后端进程"
fi

if [ "$frontend_stopped" -ne 0 ]; then
  info "没有发现需要关闭的前端进程"
fi

info "关闭流程完成"
