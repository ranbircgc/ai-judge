#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")" && pwd)"
if [[ ! -x "$project_dir/backend/.venv/bin/uvicorn" ]]; then
 echo "Backend dependencies missing. Follow SETUP.md."; exit 1
fi
if [[ ! -f "$project_dir/frontend/node_modules/vite/bin/vite.js" ]]; then
 echo "Frontend dependencies missing. Run cd frontend && npm install."; exit 1
fi
backend_pid=""; frontend_pid=""
cleanup() {
 [[ -z "$backend_pid" ]] || kill "$backend_pid" 2>/dev/null || true
 [[ -z "$frontend_pid" ]] || kill "$frontend_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM
(cd "$project_dir/backend" && exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000) &
backend_pid=$!
(cd "$project_dir/frontend" && exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --strictPort) &
frontend_pid=$!
echo "AI JUDGE is starting at http://127.0.0.1:5173/"
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do sleep 1; done
echo "One of the services stopped. Check the messages above."
exit 1
