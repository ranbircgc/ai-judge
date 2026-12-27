# Setup

Copy `.env.example` to `.env` only if you need to change the default localhost Ollama URL, timeout, or SQLite location. The default database is `backend/ai_judge.db` when the backend is started from its directory.

Ollama models are never installed by the application. Use `ollama list` to inspect local models and `ollama pull <tag>` after reviewing the provider's model card and license.

For the requested starter profile on Apple Silicon with 16 GB unified memory, use sequential generation and modest output caps. Avoid running several multi-billion parameter models concurrently.
