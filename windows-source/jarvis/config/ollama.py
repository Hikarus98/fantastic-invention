"""Environment-backed Ollama settings extracted from the legacy entry point."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping
from urllib.parse import urlsplit


@dataclass(frozen=True)
class OllamaConfig:
    """Local Ollama endpoint and model policy, with no implicit model fallback."""

    url: str
    model: str
    fallback_model: str
    timeout_seconds: int
    context_tokens: int
    keep_alive: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "OllamaConfig":
        env = os.environ if environ is None else environ
        url = env.get("VA_OLLAMA_URL", "http://localhost:11434/api/generate").strip()
        model = env.get("VA_OLLAMA_MODEL", "huihui_ai/qwen3.5-abliterated:4B").strip()
        fallback_model = env.get("VA_OLLAMA_FALLBACK_MODEL", "").strip()
        timeout_seconds = int(env.get("VA_OLLAMA_TIMEOUT", "120"))
        context_tokens = int(env.get("VA_OLLAMA_NUM_CTX", "2048"))
        keep_alive = env.get("VA_OLLAMA_KEEP_ALIVE", "30m").strip()

        if not url:
            raise ValueError("VA_OLLAMA_URL must not be empty")
        endpoint = urlsplit(url)
        if endpoint.scheme not in {"http", "https"} or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
            raise ValueError("VA_OLLAMA_URL must be an HTTP(S) URL without credentials, query or fragment")
        if not model:
            raise ValueError("VA_OLLAMA_MODEL must not be empty")
        if timeout_seconds <= 0:
            raise ValueError("VA_OLLAMA_TIMEOUT must be a positive integer")
        if context_tokens <= 0:
            raise ValueError("VA_OLLAMA_NUM_CTX must be a positive integer")
        if not keep_alive:
            raise ValueError("VA_OLLAMA_KEEP_ALIVE must not be empty")

        return cls(url, model, fallback_model, timeout_seconds, context_tokens, keep_alive)

