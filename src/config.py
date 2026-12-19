"""Central configuration, read from environment variables / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


def _path(name: str, default: Path) -> Path:
    """Relative paths in .env are resolved against the repository root."""
    p = Path(_env(name, str(default)))
    return p if p.is_absolute() else ROOT / p


@dataclass(frozen=True)
class Settings:
    # "offline" (deterministic, no API key), "openai" (any OpenAI-compatible API,
    # incl. Ollama / Groq / LM Studio) or "anthropic".
    llm_provider: str = _env("LLM_PROVIDER", "offline").lower()
    llm_model: str = _env("LLM_MODEL", "gpt-4o-mini")
    openai_api_key: str = _env("OPENAI_API_KEY", "")
    openai_base_url: str = _env("OPENAI_BASE_URL", "")
    anthropic_api_key: str = _env("ANTHROPIC_API_KEY", "")
    llm_temperature: float = float(_env("LLM_TEMPERATURE", "0"))

    # Structured store: SQLite by default, MySQL e.g.
    # mysql+pymysql://user:password@localhost:3306/medicine_db
    db_url: str = _env("DB_URL", f"sqlite:///{(ROOT / 'data' / 'medicines.db').as_posix()}")
    data_csv: Path = _path("DATA_CSV", ROOT / "data" / "medicines_sample.csv")

    # Vector store
    chroma_dir: Path = _path("CHROMA_DIR", ROOT / "data" / "chroma")
    chroma_collection: str = _env("CHROMA_COLLECTION", "medicines")
    embed_model: str = _env("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

    # Retrieval / agent behaviour
    top_k: int = int(_env("TOP_K", "10"))
    baseline_k: int = int(_env("BASELINE_K", "5"))
    max_retries: int = int(_env("MAX_RETRIES", "2"))


settings = Settings()
