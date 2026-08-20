#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONTEND_DIR="$PROJECT_ROOT/admin-vue"
PID_DIR="$PROJECT_ROOT/.run"
LOG_DIR="$PROJECT_ROOT/logs"

BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_HOST="${FRONTEND_HOST:-127.0.0.1}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

mkdir -p "$PID_DIR" "$LOG_DIR"

info() {
  printf '[物流启动] %s\n' "$1"
}

warn() {
  printf '[物流启动][WARN] %s\n' "$1" >&2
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

url_ok() {
  local url="$1"
  curl -fsS "$url" >/dev/null 2>&1
}

wait_for_url() {
  local name="$1"
  local url="$2"
  local log_file="$3"

  for _ in $(seq 1 40); do
    if url_ok "$url"; then
      info "$name 已就绪：$url"
      return 0
    fi
    sleep 0.5
  done

  warn "$name 启动后暂未响应：$url"
  warn "请查看日志：$log_file"
  return 1
}

python_cmd() {
  if [ -x "$PROJECT_ROOT/.venv/bin/python" ] \
    && "$PROJECT_ROOT/.venv/bin/python" -c 'import uvicorn' >/dev/null 2>&1; then
    PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
    return 0
  fi

  if command -v uv >/dev/null 2>&1; then
    PYTHON_BIN=""
    return 0
  fi

  warn "未找到可用的 .venv/bin/python 或 uv。请先运行：uv sync --no-install-project --dev"
  exit 1
}

ensure_node_runtime() {
  if ! command -v node >/dev/null 2>&1; then
    warn "未找到 Node.js。请安装 Node 22，并确保 node 在 PATH 中。"
    exit 1
  fi

  local node_major
  node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || true)"
  if [ -z "$node_major" ] || [ "$node_major" -lt 22 ]; then
    warn "前端需要 Node.js 22+，当前版本：$(node --version 2>/dev/null || printf 'unknown')"
    warn "请先执行：nvm use 22"
    exit 1
  fi
}

start_backend() {
  local existing_pid
  existing_pid="$(read_pid "$BACKEND_PID_FILE" || true)"

  if pid_alive "$existing_pid"; then
    info "后端已在运行，PID：$existing_pid"
    return 0
  fi

  if url_ok "http://$BACKEND_HOST:$BACKEND_PORT/health"; then
    info "后端端口已有健康服务：http://$BACKEND_HOST:$BACKEND_PORT/health"
    return 0
  fi

  python_cmd

  info "启动后端：http://$BACKEND_HOST:$BACKEND_PORT"
  (
    cd "$PROJECT_ROOT"
    if [ -n "${PYTHON_BIN:-}" ]; then
      "$PYTHON_BIN" -m app.cli migrate-db
    else
      uv run --no-sync python -m app.cli migrate-db
    fi
  ) >> "$BACKEND_LOG" 2>&1

  (
    cd "$PROJECT_ROOT"
    if [ -n "${PYTHON_BIN:-}" ]; then
      exec nohup "$PYTHON_BIN" -m uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
    else
      exec nohup uv run --no-sync uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
    fi
  ) >> "$BACKEND_LOG" 2>&1 &

  echo "$!" > "$BACKEND_PID_FILE"
  wait_for_url "后端" "http://$BACKEND_HOST:$BACKEND_PORT/health" "$BACKEND_LOG"
}

ensure_frontend_deps() {
  if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
    info "前端依赖不存在，执行 npm ci"
    (
      cd "$FRONTEND_DIR"
      npm ci
    )
  fi

  if [ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]; then
    warn "未找到 Vite 可执行文件，请检查前端依赖安装是否成功。"
    exit 1
  fi
}

start_frontend() {
  local existing_pid
  existing_pid="$(read_pid "$FRONTEND_PID_FILE" || true)"

  if pid_alive "$existing_pid"; then
    info "前端已在运行，PID：$existing_pid"
    return 0
  fi

  if url_ok "http://$FRONTEND_HOST:$FRONTEND_PORT/admin-vue/"; then
    info "前端端口已有服务：http://$FRONTEND_HOST:$FRONTEND_PORT/admin-vue/"
    return 0
  fi

  ensure_frontend_deps

  info "启动前端：http://$FRONTEND_HOST:$FRONTEND_PORT/admin-vue/"
  (
    cd "$FRONTEND_DIR"
    exec nohup "$FRONTEND_DIR/node_modules/.bin/vite" --host "$FRONTEND_HOST" --port "$FRONTEND_PORT" --strictPort
  ) >> "$FRONTEND_LOG" 2>&1 &

  echo "$!" > "$FRONTEND_PID_FILE"
  wait_for_url "前端" "http://$FRONTEND_HOST:$FRONTEND_PORT/admin-vue/" "$FRONTEND_LOG"
}

ensure_node_runtime
start_backend
start_frontend

cat <<EOF

启动完成：
  后端健康检查：http://$BACKEND_HOST:$BACKEND_PORT/health
  后台管理端：  http://$FRONTEND_HOST:$FRONTEND_PORT/admin-vue/

日志：
  后端：$BACKEND_LOG
  前端：$FRONTEND_LOG

关闭项目：
  ./scripts/stop.sh
EOF
