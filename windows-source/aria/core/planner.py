"""
Task Planner for ARIA.
Translates high-level natural language instructions into structured,
verifiable execution plans using Ollama Brain and registered tools.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from aria.ai.ollama import OllamaBrain
from aria.ai.tool_parser import ToolParser
from aria.tools.registry import registry

logger = logging.getLogger("aria.core.planner")


@dataclass
class PlanStep:
    step_id: str
    action: str
    target: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    description: str = ""
    verification_expectation: str = ""
    status: str = "PENDING"
    verification_status: str = "UNVERIFIED"
    result: Optional[Dict[str, Any]] = None
    observation: str = ""
    error: Optional[str] = None


@dataclass
class ExecutionPlan:
    plan_id: str
    goal: str
    steps: List[PlanStep] = field(default_factory=list)
    created_at: float = field(default_factory=lambda: 0.0)


SYSTEM_PLANNER_PROMPT = """You are ARIA's Task Planner, an autonomous Windows AI execution agent.
Your objective is to decompose the user's natural language goal into a sequence of concrete, verifiable action steps.

Available Tool Categories:
- powershell_execute(command, timeout_seconds): Run PowerShell command.
- search_files(root_path, pattern), read_file(file_path), write_file(file_path, content), copy_file, move_file, create_zip_archive.
- browser_open(), browser_navigate(url), browser_search(query), browser_read_page(), browser_click(selector), browser_fill(selector, text).
- launch_application(app_name, arguments), list_installed_applications(query).
- mouse_click(x, y), keyboard_type(text), keyboard_hotkey(keys), focus_window(title_query), inspect_ui_elements().
- capture_screenshot(), ocr_screen(query_text).
- remote_control_execute(tool_name, arguments).
- reddit_search_freelance_communities(topic), reddit_prepare_post(post_key, subreddit).
- premiere_inspect_project().

Rules:
1. Always generate structured JSON output with a list of "steps".
2. Each step MUST contain:
   - "action": exact tool name
   - "parameters": dictionary of parameters for the tool
   - "description": human-readable description of what this step achieves
   - "verification": how to verify success (e.g. "file_exists", "browser_loaded", "window_visible", "exit_code_zero")
3. Prefer native semantic tools (browser, powershell, filesystem, launch_application) over blind coordinate clicking.
4. Output ONLY valid JSON:
{
  "steps": [
    {"action": "...", "parameters": {...}, "description": "...", "verification": "..."}
  ]
}
"""


class TaskPlanner:
    """Generates execution plans from natural language instructions."""

    def __init__(self, brain: Optional[OllamaBrain] = None):
        self.brain = brain or OllamaBrain()

    def create_plan(self, goal: str) -> ExecutionPlan:
        """Query Ollama Brain to generate structured plan steps."""
        plan_id = str(uuid.uuid4())[:8]
        messages = [
            {"role": "system", "content": SYSTEM_PLANNER_PROMPT},
            {"role": "user", "content": f"Decompose this instruction into execution steps: {goal}"}
        ]

        try:
            res = self.brain.chat(messages, tools=None, stream=False)
            content = res.get("content", "")
            raw_steps = self._parse_steps(content)
        except Exception as e:
            logger.warning("Brain planning failed (%s), using fallback heuristic planner", e)
            raw_steps = self._fallback_plan(goal)

        steps = []
        for i, s in enumerate(raw_steps):
            if not isinstance(s, dict):
                return ExecutionPlan(plan_id=plan_id, goal=goal)
            action = s.get("action") or s.get("tool") or s.get("name")
            params = s.get("parameters", s.get("args", s.get("arguments", {})))
            if not isinstance(action, str) or not isinstance(params, dict) or not registry.get_tool(action):
                return ExecutionPlan(plan_id=plan_id, goal=goal)
            steps.append(PlanStep(
                step_id=f"{plan_id}_{i+1}",
                action=str(action),
                parameters=params,
                description=s.get("description", f"Step {i+1}: {action}"),
                verification_expectation=s.get("verification", "verify_completion")
            ))

        return ExecutionPlan(plan_id=plan_id, goal=goal, steps=steps)

    def _parse_steps(self, content: str) -> List[Dict[str, Any]]:
        # Parse structured plans before generic tool calls so verification
        # requirements and parameter names are preserved.
        try:
            data = json.loads(content)
            if isinstance(data, dict) and "steps" in data:
                return data["steps"] if isinstance(data["steps"], list) else []
            if isinstance(data, list):
                return data
        except (TypeError, ValueError):
            pass

        if not isinstance(content, str):
            return []
        calls = ToolParser.extract_tool_calls(content)
        return [{"action": c["name"], "parameters": c.get("arguments", {})} for c in calls]

    def _fallback_plan(self, goal: str) -> List[Dict[str, Any]]:
        """Rule-based fallback planner for common requests."""
        g = goal.lower()
        if "open firefox" in g and "search" in g:
            q = goal.split("search")[-1].replace("for", "").strip()
            return [
                {"action": "browser_open", "parameters": {}, "description": "Launch Firefox browser", "verification": "browser_loaded"},
                {"action": "browser_search", "parameters": {"query": q}, "description": f"Search for {q}", "verification": "browser_loaded"}
            ]
        elif "status" in g or "system" in g:
            return [
                {"action": "get_system_status", "parameters": {}, "description": "Inspect system performance", "verification": "metrics_received"}
            ]
        elif "list windows" in g:
            return [
                {"action": "list_windows", "parameters": {}, "description": "Enumerate active desktop windows", "verification": "windows_listed"}
            ]
        else:
            # An unrecognized goal must not be interpolated into a shell command.
            return []
