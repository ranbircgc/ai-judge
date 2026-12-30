# Setup

Use [Run locally](README.md#run-locally) for the complete Git/ZIP installation instructions for macOS, Linux and Windows. Both the Python API and Vite frontend must be running; GitHub alone is source hosting, not an inference service.

Copy `.env.example` to `.env` only if you need to change the default localhost Ollama URL, timeout, or SQLite location. The default database is `backend/ai_judge.db` when the backend is started from its directory.

Ollama models are never installed by the application. Use `ollama list` to inspect local models and `ollama pull <tag>` after reviewing the provider's model card and license.

For the requested starter profile on Apple Silicon with 16 GB unified memory, use sequential generation and modest output caps. Avoid running several multi-billion parameter models concurrently.

Cloud-only mode: Ollama is not required. Connect your provider in the running UI using your own key. See [CLOUD_MODE.md](CLOUD_MODE.md).
