"""
Task Executor for ARIA.
Implements the central execution loop:
OBSERVE -> ACT -> VERIFY -> RECOVER -> REPORT
Enforces human approval gates and persists step state to SQLite.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from aria.database.storage import storage
from aria.tools.registry import registry
from .planner import ExecutionPlan, PlanStep
from .approval import authorize_exact_action
from .verifier import StateVerifier
from .recovery import RecoveryManager

logger = logging.getLogger("aria.core.executor")


class TaskExecutor:
    """Orchestrates step execution with observation, verification, and recovery."""

    def __init__(
        self,
        progress_callback: Optional[Callable[[str, str], None]] = None,
        output_callback: Optional[Callable[[str], None]] = None,
        approval_callback: Optional[Callable[[str, Dict[str, Any]], bool]] = None
    ):
        self.progress_callback = progress_callback
        self.output_callback = output_callback
        self.approval_callback = approval_callback
        self.should_stop = False
        self.is_paused = False

    def emit_progress(self, desc: str, status: str) -> None:
        if self.progress_callback:
            self.progress_callback(desc, status)

    def emit_output(self, msg: str) -> None:
        logger.info(msg)
        if self.output_callback:
            self.output_callback(msg)

    def execute_plan(self, plan: ExecutionPlan, session_id: str = "default") -> Dict[str, Any]:
        """Execute all steps in plan sequentially with observation and verification."""
        self.emit_output(f"[*] Starting execution of task: '{plan.goal}' ({len(plan.steps)} steps)")
        storage.update_task_status(plan.plan_id, "RUNNING")

        completed_steps = 0
        failed_steps = 0
        blocked_steps = 0
        cancelled = False

        for i, step in enumerate(plan.steps):
            if self.should_stop:
                self.emit_output("[-] Execution cancelled by user.")
                storage.update_task_status(plan.plan_id, "CANCELLED")
                step.status = "CANCELLED"
                cancelled = True
                break

            while self.is_paused:
                time.sleep(0.5)
                if self.should_stop:
                    break
            if self.should_stop:
                step.status = "CANCELLED"
                cancelled = True
                break

            self.emit_progress(step.description, "running")
            self.emit_output(f"\n[Step {i+1}/{len(plan.steps)}] {step.description}")

            # Record step in database
            step_db_id = storage.add_task_step(
                task_id=plan.plan_id,
                step_index=i+1,
                action=step.action,
                params=step.parameters,
                status="RUNNING"
            )

            # Do not capture the user's desktop implicitly, especially before approval.
            pre_shot = ""

            # Risk and approval verification
            user_approved = False
            approved_name = step.action
            tool_def = registry.get_tool(approved_name)
            if not tool_def:
                blocked_steps += 1
                step.status = "BLOCKED"
                storage.update_step_result(step_db_id, "BLOCKED", "UNVERIFIED", observation="Unknown tool")
                break
            if tool_def.risk_level.value == "CONFIRM_REQUIRED":
                snapshot = authorize_exact_action(approved_name, step.parameters, self.approval_callback)
                user_approved = snapshot is not None and step.action == approved_name
                if user_approved:
                    step.parameters = snapshot

                if not user_approved:
                    blocked_steps += 1
                    step.status = "BLOCKED"
                    step.error = "Step requires human approval which was not granted."
                    self.emit_output(f"[!] Step {i+1} BLOCKED: Approval required.")
                    storage.update_step_result(step_db_id, "BLOCKED", "UNVERIFIED", observation="Blocked by approval gate")
                    break

            # ACT
            # Never repeat an action simply because its effects were not verified.
            max_retries = 0
            step_success = False
            for attempt in range(max_retries + 1):
                tool_res = registry.execute(approved_name, step.parameters, user_approved=user_approved)

                # VERIFY
                ver_status, ver_obs = StateVerifier.verify_step(
                    action=step.action,
                    params=step.parameters,
                    tool_result=tool_res,
                    expectation=step.verification_expectation
                )

                if ver_status == "VERIFIED_SUCCESS":
                    step_success = True
                    step.status = "COMPLETED"
                    step.verification_status = ver_status
                    step.result = tool_res
                    step.observation = ver_obs
                    self.emit_progress(step.description, "succeeded")
                    self.emit_output(f"[+] Verified: {ver_obs}")
                    storage.update_step_result(
                        step_db_id, "COMPLETED", ver_status,
                        result=tool_res, observation=ver_obs, screenshot_path=pre_shot
                    )
                    break
                else:
                    self.emit_output(f"[-] Step attempt {attempt+1} unverified: {ver_obs}")
                    if attempt < max_retries:
                        should_retry, new_params, rec_notes = RecoveryManager.attempt_recovery(
                            step.action, step.parameters, ver_obs, retry_num=attempt+1
                        )
                        if should_retry:
                            self.emit_output(f"[*] Recovery tactic applied: {rec_notes}")
                            step.parameters = new_params
                            continue

                    # Failed final attempt
                    step.status = "FAILED"
                    step.verification_status = ver_status
                    step.error = ver_obs
                    step.result = tool_res
                    storage.update_step_result(
                        step_db_id, "FAILED", ver_status,
                        result=tool_res, observation=ver_obs, screenshot_path=pre_shot
                    )

            if step_success:
                completed_steps += 1
            else:
                failed_steps += 1
                self.emit_progress(step.description, "failed")
                self.emit_output(f"[-] Step {i+1} failed verification.")
                break

        # Final Task Synthesis
        if cancelled:
            final_status = "CANCELLED"
        elif not plan.steps or blocked_steps > 0:
            final_status = "BLOCKED"
        elif failed_steps > 0 or completed_steps != len(plan.steps):
            final_status = "FAILED"
        else:
            final_status = "COMPLETED"
        summary = f"Completed {completed_steps}/{len(plan.steps)} steps. (Failed: {failed_steps}, Blocked: {blocked_steps})"
        storage.update_task_status(plan.plan_id, final_status, summary=summary)
        self.emit_output(f"\n[=] Task Finished: {final_status} — {summary}")

        return {
            "task_id": plan.plan_id,
            "goal": plan.goal,
            "status": final_status,
            "summary": summary,
            "completed_steps": completed_steps,
            "failed_steps": failed_steps,
            "blocked_steps": blocked_steps,
            "steps": [s.__dict__ for s in plan.steps]
        }
