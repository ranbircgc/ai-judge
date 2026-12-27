# Troubleshooting

- **No models detected:** run `ollama serve`, then verify with `ollama list`.
- **Generation fails:** verify each selected tag works with `ollama run <tag>` and allow enough memory for sequential loading.
- **Frontend cannot reach API:** run FastAPI on port 8000 and Vite on port 5173, or update the Vite proxy.
- **Database location surprise:** SQLite resolves relative to the backend process directory. Start the backend from `backend/` as shown in the README.
