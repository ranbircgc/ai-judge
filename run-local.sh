#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")" && pwd)"
python="$project_dir/backend/.venv/bin/python"
if [[ ! -x "$python" ]]; then
 echo "Backend dependencies missing. Follow the Run locally section of README.md."; exit 1
fi
if [[ ! -f "$project_dir/frontend/node_modules/vite/bin/vite.js" ]]; then
 echo "Frontend dependencies missing. Run npm ci from frontend/."; exit 1
fi
# Refuse to attach to an unrelated service already occupying our fixed ports.
"$python" - <<'PY'
import socket
for port in (8000, 5173):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            raise SystemExit(f"Port {port} is already in use. Stop the old instance or see TROUBLESHOOTING.md.")
PY

backend_pid=""; frontend_pid=""
cleanup() {
 [[ -z "$frontend_pid" ]] || kill "$frontend_pid" 2>/dev/null || true
 [[ -z "$backend_pid" ]] || kill "$backend_pid" 2>/dev/null || true
 [[ -z "$frontend_pid" ]] || wait "$frontend_pid" 2>/dev/null || true
 [[ -z "$backend_pid" ]] || wait "$backend_pid" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# Use the local catalog, not /health, because Ollama is optional and may be slow.
wait_ready() {
 "$python" - "$1" "$2" <<'PY'
import json
import os
import sys
import time
import urllib.request

pid, url = int(sys.argv[1]), sys.argv[2]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
deadline = time.monotonic() + 45
while time.monotonic() < deadline:
    try:
        os.kill(pid, 0)
    except OSError:
        raise SystemExit(1)
    try:
        with opener.open(url, timeout=1) as response:
            if response.status == 200 and isinstance(json.load(response), list):
                os.kill(pid, 0)
                raise SystemExit(0)
    except (OSError, ValueError):
        pass
    time.sleep(0.25)
raise SystemExit(1)
PY
}
echo "Starting AI Judge backend..."
(cd "$project_dir/backend" && exec "$python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
backend_pid=$!
if ! wait_ready "$backend_pid" "http://127.0.0.1:8000/api/v1/benchmarks/catalog"; then
 echo "Backend did not become ready. Check the messages above."; exit 1
fi
echo "Starting AI Judge frontend..."
(cd "$project_dir/frontend" && exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --strictPort) &
frontend_pid=$!
if ! wait_ready "$frontend_pid" "http://127.0.0.1:5173/api/v1/benchmarks/catalog"; then
 echo "Frontend could not reach the backend. Check the messages above."; exit 1
fi
echo "AI Judge is ready at http://127.0.0.1:5173/"
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do sleep 1; done
echo "One of the services stopped. Check the messages above."
exit 1
