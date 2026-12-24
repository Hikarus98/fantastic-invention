"""
Central Autonomous AI Agent for ARIA.
Combines TaskPlanner, TaskExecutor, Memory, ToolRegistry, and Ollama Brain
into an end-to-end execution system.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from aria.ai.ollama import OllamaBrain
from aria.database.storage import storage
from aria.mcp.manager import mcp_manager
from aria.tools.registry import registry
from aria.voice.speech_output import speak
from .planner import TaskPlanner, ExecutionPlan
from .executor import TaskExecutor
from .task_manager import TaskManager

logger = logging.getLogger("aria.core.agent")


class AriaAgent:
    """The central ARIA autonomous computer agent."""

    def __init__(
        self,
        brain: Optional[OllamaBrain] = None,
        session_id: str = "default"
    ):
        self.brain = brain or OllamaBrain()
        self.session_id = session_id
        self.planner = TaskPlanner(self.brain)
        self.task_manager = TaskManager(self.planner)
        # Starting workers or connecting configured external tools requires an
        # explicit runtime action. Importing the module only constructs state.

    def select_planner_brain(self, brain) -> None:
        """Select the AI for future requests; no inference or connection at selection."""
        self.brain = brain
        self.planner = TaskPlanner(brain)
        self.task_manager.planner = self.planner

    def process_instruction(
        self,
        instruction: str,
        user_approved: bool = False,
        progress_callback: Optional[Callable[[str, str], None]] = None,
        output_callback: Optional[Callable[[str], None]] = None,
        spoken_response: bool = False,
        approval_callback: Optional[Callable[[str, Dict[str, Any]], bool]] = None
    ) -> Dict[str, Any]:
        """
        Process user natural language instruction:
        1. Store conversation
        2. Plan task
        3. Execute with verification
        4. Report final result
        """
        from aria.ai.cloud_planner import contains_credential_text
        if contains_credential_text(instruction):
            return {"status":"BLOCKED","summary":"Credential-like text detected. Use AI Provider / API Key settings instead."}
        logger.info("Processing ARIA instruction.")
        storage.add_message(self.session_id, "user", instruction)

        # Create Plan
        plan = TaskPlanner(self.brain).create_plan(instruction)
        storage.create_task(plan.plan_id, self.session_id, instruction)

        # Execute Plan
        executor = TaskExecutor(
            progress_callback=progress_callback,
            output_callback=output_callback,
            # A broad boolean does not constitute approval of a specific action.
            approval_callback=approval_callback
        )
        result = executor.execute_plan(plan, session_id=self.session_id)

        # Store response
        summary_msg = f"Task '{instruction}' finished with status {result['status']}. {result['summary']}"
        storage.add_message(self.session_id, "assistant", summary_msg)

        if spoken_response:
            speak(f"Task completed: {result['status']}. {result['summary']}")

        return result


agent = AriaAgent()
