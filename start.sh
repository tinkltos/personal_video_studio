#!/usr/bin/env bash
#
# Start Local AI Video Studio: backend (FastAPI) + frontend (Vite).
#
#   ./start.sh              start both, in the background
#   ./start.sh --stop       stop both
#   ./start.sh --status     show what is running
#   ./start.sh --restart    stop, then start
#   ./start.sh --backend    only the backend
#   ./start.sh --frontend   only the frontend
#
# Both services log to logs/ and are detached, so closing this terminal (or
# Ctrl-C here) does not kill them. Open http://localhost:5173 when ready.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO"

LOG_DIR="$REPO/logs"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

# Pick a Python venv if one exists; otherwise fall back to python3 on PATH.
if   [ -x "$REPO/venv/bin/python" ];   then PY="$REPO/venv/bin/python"
elif [ -x "$REPO/.venv/bin/python" ];  then PY="$REPO/.venv/bin/python"
else PY="python3"; fi

mkdir -p "$LOG_DIR"

# ---------------------------------------------------------------- helpers

# Read the PID a service last wrote down (empty if not running).
read_pid() {
  local f="$LOG_DIR/$1.pid" pid
  [ -f "$f" ] || return 0
  pid="$(cat "$f" 2>/dev/null || true)"
  [ -n "$pid" ] && echo "$pid"
}

# True if the PID is alive AND belongs to this project (guard against a
# recycled PID that now belongs to an unrelated process).
alive() {
  local pid="$1"
  [ -n "$pid" ] || return 1
  ps -p "$pid" >/dev/null 2>&1 || return 1
  case "$(ps -p "$pid" -o command= 2>/dev/null)" in
    *local_ai_video_studio/app.py*|*vite*) return 0 ;;
    *) return 1 ;;
  esac
}

stop_one() {
  local name="$1" pid
  pid="$(read_pid "$name.pid")"
  if alive "$pid"; then
    echo "  stopping $name (pid $pid)"
    kill "$pid" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      alive "$pid" || break
      sleep 0.5
    done
    alive "$pid" && { echo "  $name still up, SIGKILL"; kill -9 "$pid" 2>/dev/null || true; }
  else
    echo "  $name not running"
  fi
  rm -f "$LOG_DIR/$name.pid"
}

# Also catch a service started some other way (e.g. by hand) that owns the port.
stop_port() {
  local port="$1" name="$2" pids
  pids="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)"
  [ -z "$pids" ] && { echo "  port $port free"; return 0; }
  echo "  port $port busy (${pids//$'\n'/ }) - stopping leftover $name"
  # shellcheck disable=SC2086
  kill $pids 2>/dev/null || true
  sleep 2
}

wait_http() {
  local port="$2" path="$3" name="$4" i
  # Probe with "localhost", never a bare 127.0.0.1: Vite binds only the IPv6
  # loopback (::1) by default, so an IPv4-only probe reports a healthy server
  # as unreachable. "localhost" resolves to whichever stack it bound.
  local url="http://localhost:$port$path"
  for i in $(seq 1 40); do
    if curl -fsS -m 3 -o /dev/null "$url" 2>/dev/null; then
      echo "  $name ready -> $url"
      return 0
    fi
    sleep 0.5
  done
  echo "  WARNING: $name did not answer $url within 20s (check $LOG_DIR)" >&2
  return 1
}

start_backend() {
  if alive "$(read_pid backend.pid)"; then
    echo "  backend already running (pid $(read_pid backend.pid))"
    return 0
  fi
  echo "  starting backend :$BACKEND_PORT"
  # src layout: the package lives under src/, so it must be importable.
  PYTHONPATH="$REPO/src" PYTHONUNBUFFERED=1 \
    nohup "$PY" "$REPO/src/local_ai_video_studio/app.py" \
    >"$BACKEND_LOG" 2>&1 </dev/null &
  # uvicorn runs with a reloader, so the spawned PID is the parent; resolve the
  # process that actually owns the port (which can change across reloads).
  wait_http localhost "$BACKEND_PORT" "/api/comfyui/status" backend
  port_pid "$BACKEND_PORT" | head -1 >"$LOG_DIR/backend.pid"
}

# Echo the PIDs listening on a local port (may be parent + worker).
port_pid() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null || true
}

start_frontend() {
  if alive "$(read_pid frontend.pid)"; then
    echo "  frontend already running (pid $(read_pid frontend.pid))"
    return 0
  fi
  if [ ! -d "$REPO/frontend/node_modules" ]; then
    echo "  installing frontend dependencies (first run)..."
    (cd "$REPO/frontend" && npm install)
  fi
  echo "  starting frontend :$FRONTEND_PORT"
  # npm resolves package.json from the CWD, so it must run inside frontend/;
  # running it from the repo root fails with ENOENT.
  (cd "$REPO/frontend" && \
     nohup npm run dev -- --port "$FRONTEND_PORT" --strictPort \
       >"$FRONTEND_LOG" 2>&1 </dev/null &)
  wait_http localhost "$FRONTEND_PORT" "/" frontend
  port_pid "$FRONTEND_PORT" | head -1 >"$LOG_DIR/frontend.pid"
}

do_start() {
  local only="${1:-both}"
  echo "==> starting Local AI Video Studio"
  [ "$only" = frontend ] || start_backend
  [ "$only" = backend  ] || start_frontend
  if [ "$only" = both ]; then
    cat <<EOF

  Ready.
    UI       http://localhost:$FRONTEND_PORT
    API docs http://localhost:$BACKEND_PORT/docs

  Logs:   tail -f logs/backend.log logs/frontend.log
  Stop:   ./start.sh --stop
EOF
  fi
}

do_stop() {
  echo "==> stopping Local AI Video Studio"
  stop_port "$BACKEND_PORT" backend
  stop_port "$FRONTEND_PORT" frontend
  stop_one backend
  stop_one frontend
  rm -f "$LOG_DIR"/backend.pid "$LOG_DIR"/frontend.pid
  echo "  done"
}

do_status() {
  echo "==> Local AI Video Studio"
  # lsof is the ground truth: a service started by hand still shows up here.
  local port pids
  for port in "$BACKEND_PORT" "$FRONTEND_PORT"; do
    pids="$(port_pid "$port" | tr '\n' ' ')"
    if [ -n "${pids// /}" ]; then
      echo "  port $port  RUNNING pid(s): $pids"
    else
      echo "  port $port  stopped"
    fi
  done
  if curl -fsS -m 4 -o /dev/null "http://localhost:$FRONTEND_PORT/" 2>/dev/null; then
    echo "  UI        http://localhost:$FRONTEND_PORT  (reachable)"
  else
    echo "  UI        not answering"
  fi
  if curl -fsS -m 4 -o /dev/null "http://localhost:$BACKEND_PORT/docs" 2>/dev/null; then
    echo "  API docs  http://localhost:$BACKEND_PORT/docs  (reachable)"
  fi
}

# ---------------------------------------------------------------- entry

case "${1:-start}" in
  start)           do_start both ;;
  --stop|stop)     do_stop ;;
  --restart|restart) do_stop; echo; do_start both ;;
  --status|status) do_status ;;
  --backend)       do_start backend ;;
  --frontend)      do_start frontend ;;
  -h|--help|help)
    sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac