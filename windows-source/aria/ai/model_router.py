"""
Model Router for ARIA.
Detects available models, manages model switching, and routes tasks based on capabilities.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from aria.config.settings import settings
from .ollama import OllamaBrain


class ModelRouter:
    """Manages AI models and dynamic capability routing."""

    def __init__(self, brain: Optional[OllamaBrain] = None):
        self.brain = brain or OllamaBrain()

    def get_status(self) -> Dict[str, Any]:
        """Returns active model details, available models, and capabilities."""
        models = self.brain.get_available_models()
        active = self.brain.model
        caps = self.brain.detect_model_capabilities(active)
        return {
            "provider": settings.ai_provider,
            "base_url": self.brain.base_url,
            "active_model": active,
            "capabilities": caps,
            "supports_tools": "tools" in caps,
            "supports_vision": "vision" in caps,
            "available_models": [m.get("name") for m in models],
            "models_raw": models
        }

    def switch_model(self, model_name: str) -> bool:
        """Switch active Ollama model."""
        if not isinstance(model_name, str) or not model_name.strip():
            return False
        model_name = model_name.strip()
        if not any(m.get("name") == model_name for m in self.brain.get_available_models() if isinstance(m, dict)):
            return False
        settings.update_model(model_name)
        self.brain.model = model_name
        return True


model_router = ModelRouter()
