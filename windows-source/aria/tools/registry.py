"""
Central Tool Registry for ARIA.
Provides registration, risk-based access control, schema generation for Ollama/MCP,
and verifiable tool execution.
"""

from __future__ import annotations

import inspect
import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("aria.tools.registry")


class RiskLevel(Enum):
    SAFE = "SAFE"                          # Can execute autonomously without confirmation
    CONFIRM_REQUIRED = "CONFIRM_REQUIRED"  # Requires human approval or explicit override


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: Dict[str, Any]
    func: Callable[..., Any]
    risk_level: RiskLevel = RiskLevel.SAFE
    category: str = "general"

    def to_ollama_format(self) -> Dict[str, Any]:
        """Convert to Ollama / OpenAI tool specification."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }


class ToolRegistry:
    """Central catalog of callable capabilities."""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        risk_level: RiskLevel = RiskLevel.SAFE,
        category: str = "general"
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator to register a function as an ARIA tool."""
        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            self._tools[name.lower()] = ToolDefinition(
                name=name,
                description=description,
                parameters=parameters,
                func=func,
                risk_level=risk_level,
                category=category
            )
            return func
        return decorator

    def register_tool(self, tool_def: ToolDefinition) -> None:
        self._tools[tool_def.name.lower()] = tool_def

    def get_tool(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name.lower())

    def list_tools(self, category: Optional[str] = None) -> List[ToolDefinition]:
        if category:
            return [t for t in self._tools.values() if t.category == category]
        return list(self._tools.values())

    def get_ollama_tools(self) -> List[Dict[str, Any]]:
        return [t.to_ollama_format() for t in self._tools.values()]

    def execute(
        self,
        name: str,
        arguments: Dict[str, Any],
        user_approved: bool = False
    ) -> Dict[str, Any]:
        """Execute tool with permission checks and error capture."""
        tool = self.get_tool(name)
        if not tool:
            return {
                "success": False,
                "error": f"Tool '{name}' is not registered in ARIA.",
                "verified": False
            }

        # Check risk level
        if tool.risk_level == RiskLevel.CONFIRM_REQUIRED and not user_approved:
            return {
                "success": False,
                "blocked": True,
                "error": f"Tool '{name}' is marked CONFIRM_REQUIRED and requires explicit user approval.",
                "verified": False
            }

        try:
            # Call tool
            if not isinstance(arguments, dict):
                return {"success": False, "error": "Tool arguments must be an object.", "verified": False}
            result = tool.func(**arguments)
            if isinstance(result, dict) and result.get("success") is False:
                return {"success": False, "result": result, "error": "Tool reported failure.", "verified": False}
            return {
                "success": True,
                "result": result,
                "verified": False
            }
        except TypeError as te:
            logger.warning("Tool signature mismatch for %s (%s)", name, type(te).__name__)
            return {
                "success": False,
                "error": f"Invalid arguments for '{name}'.",
                "verified": False
            }
        except Exception as e:
            logger.error("Error executing tool %s: %s", name, e, exc_info=True)
            return {
                "success": False,
                "error": f"Execution failure in '{name}': {str(e)}",
                "verified": False
            }


registry = ToolRegistry()
