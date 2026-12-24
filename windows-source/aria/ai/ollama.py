"""
Ollama Brain Client for ARIA.
Provides streaming chat, capability detection (tools, vision, thinking),
context window management, retries, and unified tool execution routing.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple

from aria.config.settings import settings
from .tool_parser import ToolParser

logger = logging.getLogger("aria.ai.ollama")


class OllamaBrain:
    """Central AI engine connecting ARIA to local Ollama instance."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        endpoint = urlsplit(self.base_url)
        if endpoint.scheme not in {"http", "https"} or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
            raise ValueError("Ollama endpoint must be an HTTP(S) URL without credentials, query or fragment.")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout
        self.capabilities_cache: Dict[str, List[str]] = {}
        self.last_stats: Dict[str, Any] = {}

    def get_available_models(self) -> List[Dict[str, Any]]:
        """List models installed locally in Ollama."""
        url = f"{self.base_url}/api/tags"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ARIA-Agent/2.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = data.get("models", []) if isinstance(data, dict) else []
                if not isinstance(models, list):
                    return []
                valid = []
                for m in models:
                    if not isinstance(m, dict) or not isinstance(m.get("name"), str) or not m["name"].strip():
                        continue
                    valid.append(m)
                    details = m.get("details")
                    caps = (details.get("capabilities", []) if isinstance(details, dict) else []) or m.get("capabilities", [])
                    if isinstance(caps, list) and all(isinstance(c, str) for c in caps):
                        self.capabilities_cache[m["name"]] = caps
                return valid
        except Exception as exc:
            logger.warning("Failed to query Ollama models at %s: %s", url, exc)
            return []

    def detect_model_capabilities(self, model_name: Optional[str] = None) -> List[str]:
        """Inspect model capabilities (e.g. ['tools', 'vision', 'thinking'])."""
        m = model_name or self.model
        if m in self.capabilities_cache:
            return self.capabilities_cache[m]

        url = f"{self.base_url}/api/show"
        try:
            payload = json.dumps({"name": m}).encode("utf-8")
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                details = data.get("details")
                caps = (details.get("capabilities", []) if isinstance(details, dict) else []) or data.get("capabilities", [])
                if not isinstance(caps, list) or not all(isinstance(c, str) for c in caps):
                    return []
                self.capabilities_cache[m] = caps
                return caps
        except Exception as exc:
            logger.debug("Failed to detect capabilities for %s: %s", m, exc)
            # Query tags as fallback
            self.get_available_models()
            return self.capabilities_cache.get(m, ["completion"])

    def supports_tools(self, model_name: Optional[str] = None) -> bool:
        caps = self.detect_model_capabilities(model_name)
        return "tools" in caps

    def supports_vision(self, model_name: Optional[str] = None) -> bool:
        caps = self.detect_model_capabilities(model_name)
        return "vision" in caps

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        stream: bool = False,
        on_chunk: Optional[Callable[[str], None]] = None,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """
        Sends chat conversation to Ollama.
        Returns:
            {
                "content": str,
                "tool_calls": List[Dict[str, Any]],
                "stats": Dict[str, Any]
            }
        """
        url = f"{self.base_url}/api/chat"
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._prune_context(messages),
            "stream": stream,
            "options": {
                "num_ctx": settings.ollama_context_tokens,
            },
            "keep_alive": settings.ollama_keep_alive,
        }

        # Add tools if supported and provided
        use_native_tools = tools and self.supports_tools(self.model)
        if use_native_tools:
            payload["tools"] = tools

        # Retry loop
        last_error = None
        self.last_stats = {}
        for attempt in range(max_retries + 1):
            try:
                start_t = time.perf_counter()
                body = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    url, data=body, headers={"Content-Type": "application/json"}
                )

                if stream:
                    content_acc = []
                    tool_calls_acc = []
                    done_received = False
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        for line in resp:
                            if not line:
                                continue
                            line_str = line.decode("utf-8").strip()
                            if not line_str:
                                continue
                            data = json.loads(line_str)
                            msg = data.get("message", {})
                            chunk = msg.get("content", "")
                            if chunk:
                                content_acc.append(chunk)
                                if on_chunk:
                                    on_chunk(chunk)
                            if isinstance(msg.get("tool_calls"), list):
                                tool_calls_acc.extend(ToolParser._normalize_calls(msg["tool_calls"]))
                            if data.get("done") is True:
                                done_received = True
                                self.last_stats = {
                                    "eval_count": data.get("eval_count", 0),
                                    "eval_duration_ms": (data.get("eval_duration", 0) / 1_000_000),
                                    "total_duration_s": time.perf_counter() - start_t
                                }

                    if not done_received:
                        raise RuntimeError("Ollama stream ended before completion.")
                    full_content = "".join(content_acc)
                    # If model didn't return native tool calls, run fallback ToolParser
                    if not tool_calls_acc:
                        tool_calls_acc = ToolParser.extract_tool_calls(full_content)

                    return {
                        "content": full_content,
                        "tool_calls": tool_calls_acc,
                        "stats": self.last_stats
                    }
                else:
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        msg = data.get("message", {})
                        content = msg.get("content", "")
                        tool_calls = []
                        if isinstance(msg.get("tool_calls"), list):
                            tool_calls = ToolParser._normalize_calls(msg["tool_calls"])
                        if not tool_calls:
                            tool_calls = ToolParser.extract_tool_calls(content)

                        self.last_stats = {
                            "eval_count": data.get("eval_count", 0),
                            "eval_duration_ms": (data.get("eval_duration", 0) / 1_000_000),
                            "total_duration_s": time.perf_counter() - start_t
                        }
                        return {
                            "content": content,
                            "tool_calls": tool_calls,
                            "stats": self.last_stats
                        }

            except urllib.error.HTTPError as e:
                err_text = e.read().decode("utf-8", errors="ignore")
                logger.warning("Ollama HTTP %d (attempt %d/%d): %s", e.code, attempt+1, max_retries+1, err_text)
                last_error = RuntimeError(f"Ollama HTTP {e.code}: {err_text}")
                if e.code == 404 and settings.ollama_fallback_model:
                    logger.info("Switching to fallback model %s", settings.ollama_fallback_model)
                    self.model = settings.ollama_fallback_model
                    payload["model"] = self.model
            except Exception as e:
                logger.warning("Ollama connection error (attempt %d/%d): %s", attempt+1, max_retries+1, e)
                last_error = e

            time.sleep(1.0)

        raise last_error or RuntimeError("Ollama execution failed after retries.")

    def _prune_context(self, messages: List[Dict[str, Any]], max_chars: int = 32000) -> List[Dict[str, Any]]:
        """Keep system message and most recent turns within context budget."""
        if not messages:
            return []
        system_msgs = [m for m in messages if m.get("role") == "system"]
        other_msgs = [m for m in messages if m.get("role") != "system"]

        if any(not isinstance(m.get("content", ""), str) for m in messages):
            raise ValueError("Conversation content must be text.")
        total_len = sum(len(m.get("content", "")) for m in system_msgs)
        if total_len > max_chars or (other_msgs and total_len + len(other_msgs[-1].get("content", "")) > max_chars):
            raise ValueError("Latest message exceeds the configured context budget.")
        pruned_others = []
        for m in reversed(other_msgs):
            m_len = len(m.get("content", ""))
            if total_len + m_len > max_chars:
                break
            pruned_others.append(m)
            total_len += m_len

        return system_msgs + list(reversed(pruned_others))
