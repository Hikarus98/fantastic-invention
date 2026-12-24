"""
Tool Call Parser and Router for models without native tool-calling capabilities.
Extracts structured tool calls from Markdown code blocks, raw JSON,
XML tags (<tool_call>), and semi-structured text.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple


class ToolParser:
    """Extracts tool calls from LLM outputs across various formatting styles."""

    @staticmethod
    def extract_tool_calls(text: str) -> List[Dict[str, Any]]:
        """
        Attempts multiple extraction strategies:
        1. Native JSON array or object
        2. Markdown fenced code blocks (```json ... ```)
        3. XML-style <tool_call>...</tool_call>
        4. Embedded JSON action schema: {"action": "...", "params": {...}}
        """
        text = text.strip()
        calls = []

        # Strategy 1: XML tags <tool_call> ... </tool_call>
        xml_matches = re.findall(r"<tool_call>(.*?)</tool_call>", text, re.DOTALL | re.IGNORECASE)
        for m in xml_matches:
            parsed = ToolParser._try_parse_json(m.strip())
            if parsed:
                calls.extend(ToolParser._normalize_calls(parsed))
        if calls:
            return calls

        # Strategy 2: Markdown ```json ... ``` blocks
        code_blocks = re.findall(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        for block in code_blocks:
            parsed = ToolParser._try_parse_json(block.strip())
            if parsed:
                calls.extend(ToolParser._normalize_calls(parsed))
        if calls:
            return calls

        # Strategy 3: Check if entire text or curly-brace substring is JSON
        # Look for outermost {...} or [...]
        bracket_match = re.search(r"(\[.*\]|\{.*\})", text, re.DOTALL)
        if bracket_match:
            parsed = ToolParser._try_parse_json(bracket_match.group(1))
            if parsed:
                calls.extend(ToolParser._normalize_calls(parsed))
        if calls:
            return calls

        return []

    @staticmethod
    def _try_parse_json(text: str) -> Optional[Any]:
        try:
            return json.loads(text)
        except Exception:
            # Try cleaning trailing commas
            cleaned = re.sub(r",\s*([\]\}])", r"\1", text)
            try:
                return json.loads(cleaned)
            except Exception:
                return None

    @staticmethod
    def _normalize_calls(parsed: Any) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        if isinstance(parsed, list):
            for item in parsed:
                normalized.extend(ToolParser._normalize_single(item))
        elif isinstance(parsed, dict):
            # Check if dict has 'tools' or 'actions' or 'tool_calls'
            for key in ("actions", "tools", "tool_calls", "steps"):
                if key in parsed and isinstance(parsed[key], list):
                    for sub in parsed[key]:
                        normalized.extend(ToolParser._normalize_single(sub))
                    return normalized
            normalized.extend(ToolParser._normalize_single(parsed))
        return normalized

    @staticmethod
    def _normalize_single(item: Any) -> List[Dict[str, Any]]:
        if not isinstance(item, dict):
            return []

        if isinstance(item.get("function"), dict):
            source = item["function"]
            name = source.get("name")
            args = source.get("arguments", {})
        elif "action" in item:
            name = item["action"]
            args = item.get("params", {})
        else:
            name = item.get("name") or item.get("tool") or item.get("command")
            args = item.get("arguments", item.get("parameters", item.get("args", {})))

        if not isinstance(name, str) or not name.strip():
            return []
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except (ValueError, TypeError):
                return []
        if not isinstance(args, dict):
            return []
        args = dict(args)
        if "action" in item and item.get("target") and "target" not in args:
            args["target"] = item["target"]
        return [{"name": name.strip(), "arguments": args}]
