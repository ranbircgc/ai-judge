from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    database_url: str = "sqlite:///./ai_judge.db"
    ollama_url: str = "http://127.0.0.1:11434"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    request_timeout: int = 180
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="AI_JUDGE_")

@lru_cache
def get_settings() -> Settings:
    return Settings()
