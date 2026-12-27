# Troubleshooting

- **No models detected:** run `ollama serve`, then verify with `ollama list`.
- **Generation fails:** verify each selected tag works with `ollama run <tag>` and allow enough memory for sequential loading.
- **Frontend cannot reach API:** run FastAPI on port 8000 and Vite on port 5173, or update the Vite proxy.
- **Database location surprise:** SQLite resolves relative to the backend process directory. Start the backend from `backend/` as shown in the README.

- **Cloud provider connection fails:** check your key, provider permissions, quota, network and selected model. Do not paste keys into public issues.
- **Cloud run disabled:** select valid generators and judge, then check the explicit cloud consent.
- **No Ollama:** choose only cloud models to evaluate without the local runtime.
