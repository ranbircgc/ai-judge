# Troubleshooting

- **No models detected:** open the Ollama desktop app or run `ollama serve` if the local server is not already running. In a separate terminal run `ollama list` and pull a compatible chat model if needed. The embedding-only and cloud tags in Ollama are not local generator choices.
- **Generation fails:** verify each selected tag works with `ollama run <tag>` and allow enough memory for sequential loading.
- **Frontend cannot reach API:** check `http://127.0.0.1:8000/api/v1/health` and run FastAPI on port 8000 with Vite on port 5173. Open `http://127.0.0.1:5173`. The documented launcher uses loopback only. If a port is occupied, close the old instance or deliberately configure both the API and proxy; do not expose the API to your network. A degraded health result because Ollama is unavailable is expected for cloud-only mode.
- **Database location surprise:** SQLite resolves relative to the backend process directory. Start the backend from `backend/` as shown in the README.

- **Cloud provider connection fails:** check your key, provider permissions, quota, network and selected model. Do not paste keys into public issues.
- **Cloud run disabled:** select valid generators and judge, then check the explicit cloud consent.
- **No Ollama:** the interface runs, but real evaluation requires an inference model. Choose only explicitly connected cloud models to evaluate without local Ollama. Provider accounts, keys and quotas are not bundled.
- **Dependency install or Vite engine error:** use Node 24.15+ in the 24.x line (or compatible Node 22.22.2+ / 26+) and Python 3.12; rerun the clean install commands in [README](README.md#run-locally).
