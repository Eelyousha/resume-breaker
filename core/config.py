from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


@dataclass
class LLMConfig:
    provider: str = "openrouter"
    model: str = "openrouter/anthropic/claude-3.5-sonnet"
    base_url: str = "https://openrouter.ai/api/v1"
    api_key: Optional[str] = None
    temperature: float = 0.2
    max_tokens: int = 4096


@dataclass
class QdrantConfig:
    host: str = "localhost"
    port: int = 6333
    collection_name: str = "resume_facts"
    vector_size: int = 384


@dataclass
class AppConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    qdrant: QdrantConfig = field(default_factory=QdrantConfig)
    telegram_token: Optional[str] = None
    output_dir: Path = Path("data/output")


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def llm_from_env() -> LLMConfig:
    provider = _env("LLM_PROVIDER", "openrouter").strip().lower()

    presets = {
        "ollama": LLMConfig(
            provider="ollama",
            model=_env("LLM_MODEL", "llama3.2"),
            base_url=_env("OLLAMA_BASE_URL", "http://localhost:11434/v1").rstrip("/") + "/v1"
            if not _env("OLLAMA_BASE_URL", "").endswith("/v1")
            else _env("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key=_env("OLLAMA_API_KEY") or "ollama",
            temperature=float(_env("LLM_TEMPERATURE", "0.2")),
            max_tokens=int(_env("LLM_MAX_TOKENS", "4096")),
        ),
        "openrouter": LLMConfig(
            provider="openrouter",
            model=_env("LLM_MODEL", "openrouter/anthropic/claude-3.5-sonnet"),
            base_url=_env("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            api_key=_env("OPENROUTER_API_KEY"),
            temperature=float(_env("LLM_TEMPERATURE", "0.2")),
            max_tokens=int(_env("LLM_MAX_TOKENS", "4096")),
        ),
    }

    cfg = presets.get(provider, presets["openrouter"]).copy()

    overrides = {
        k: v
        for k, v in [
            ("model", _env("LLM_MODEL")),
            ("base_url", _env("LLM_BASE_URL")),
            ("api_key", _env("LLM_API_KEY")),
        ]
        if v
    }
    for k, v in overrides.items():
        setattr(cfg, k, v)

    return cfg


def qdrant_from_env() -> QdrantConfig:
    return QdrantConfig(
        host=_env("QDRANT_HOST", "localhost"),
        port=int(_env("QDRANT_PORT", "6333")),
        collection_name=_env("QDRANT_COLLECTION", "resume_facts"),
        vector_size=int(_env("QDRANT_VECTOR_SIZE", "384")),
    )


def app_config_from_env() -> AppConfig:
    return AppConfig(
        llm=llm_from_env(),
        qdrant=qdrant_from_env(),
        telegram_token=_env("TELEGRAM_BOT_TOKEN") or None,
        output_dir=Path(_env("OUTPUT_DIR", "data/output")),
    )