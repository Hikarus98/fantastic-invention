"""
Global Configuration and Settings for ARIA.
Supports .env files, system environment variables, dynamic model detection,
and security permission thresholds.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = ROOT_DIR / "logs"
ARTIFACTS_DIR = DATA_DIR / "artifacts"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


def _load_env_file(env_path: Path) -> Dict[str, str]:
    values = {}
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip().strip("'\"")
    return values


_env_vars = _load_env_file(ROOT_DIR / ".env")


@dataclass
class AriaSettings:
    """Central configuration for ARIA execution agent."""

    # AI Brain
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", _env_vars.get("AI_PROVIDER", "ollama")))
    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", _env_vars.get("OLLAMA_BASE_URL", "http://localhost:11434")).rstrip("/"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", _env_vars.get("OLLAMA_MODEL", os.getenv("VA_OLLAMA_MODEL", "huihui_ai/qwen3.5-abliterated:4B"))))
    ollama_fallback_model: str = field(default_factory=lambda: os.getenv("OLLAMA_FALLBACK_MODEL", _env_vars.get("OLLAMA_FALLBACK_MODEL", "")))
    ollama_timeout: int = field(default_factory=lambda: int(os.getenv("OLLAMA_TIMEOUT", _env_vars.get("OLLAMA_TIMEOUT", "120"))))
    ollama_context_tokens: int = field(default_factory=lambda: int(os.getenv("OLLAMA_NUM_CTX", _env_vars.get("OLLAMA_NUM_CTX", "8192"))))
    ollama_keep_alive: str = field(default_factory=lambda: os.getenv("OLLAMA_KEEP_ALIVE", _env_vars.get("OLLAMA_KEEP_ALIVE", "30m")))

    # Database & Storage
    db_path: Path = field(default_factory=lambda: DATA_DIR / "aria_memory.db")
    artifacts_dir: Path = field(default_factory=lambda: ARTIFACTS_DIR)
    screenshots_dir: Path = field(default_factory=lambda: SCREENSHOTS_DIR)
    logs_dir: Path = field(default_factory=lambda: LOGS_DIR)

    # Security & Execution Controls
    require_approval_for_dangerous: bool = True
    dangerous_actions: List[str] = field(default_factory=lambda: [
        "DELETE_FILE", "REMOVE_DIRECTORY", "FORMAT_DRIVE", "TERMINATE_PROCESS",
        "PUBLISH_CONTENT", "SUBMIT_APPLICATION", "SEND_EMAIL", "PURCHASE",
        "EXECUTE_POWERSHELL_UNSAFE", "CHANGE_SECURITY_SETTINGS"
    ])

    # Browser
    browser_type: str = field(default_factory=lambda: os.getenv("BROWSER_TYPE", "firefox"))  # firefox, chromium, chrome, edge
    browser_headless: bool = field(default_factory=lambda: os.getenv("BROWSER_HEADLESS", "false").lower() in ("true", "1", "yes"))
    browser_user_data_dir: Optional[Path] = field(default_factory=lambda: DATA_DIR / "browser_profile")

    # Remote Agent
    remote_host: str = field(default_factory=lambda: os.getenv("ARIA_REMOTE_HOST", "127.0.0.1"))
    remote_port: int = field(default_factory=lambda: int(os.getenv("ARIA_REMOTE_PORT", "9443")))
    remote_auth_key: str = field(default_factory=lambda: os.getenv("ARIA_REMOTE_KEY", _env_vars.get("ARIA_REMOTE_KEY", "")))

    # Voice & Language
    wake_word: str = field(default_factory=lambda: os.getenv("ARIA_WAKE_WORD", "aria").lower())
    whisper_model: str = field(default_factory=lambda: os.getenv("WHISPER_MODEL", "small"))
    supported_languages: List[str] = field(default_factory=lambda: ["en", "te"])  # English, Telugu

    # MCP Servers
    mcp_config_path: Path = field(default_factory=lambda: ROOT_DIR / "mcp_config.json")

    def update_model(self, model_name: str) -> None:
        self.ollama_model = model_name
        # Persist to .env if desired
        _env_vars["OLLAMA_MODEL"] = model_name


settings = AriaSettings()
