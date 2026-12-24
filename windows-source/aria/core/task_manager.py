"""
Persistent Task Manager for ARIA.
Maintains the task execution queue, scheduling, background workers,
and thread-safe task cancellation.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from aria.database.storage import storage
from .planner import TaskPlanner, ExecutionPlan
from .executor import TaskExecutor

logger = logging.getLogger("aria.core.task_manager")


class TaskManager:
    """Manages active, pending, and scheduled tasks."""

    def __init__(self, planner: Optional[TaskPlanner] = None):
        self.planner = planner or TaskPlanner()
        self.task_queue: queue.Queue = queue.Queue()
        self.active_executors: Dict[str, TaskExecutor] = {}
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._worker_thread = threading.Thread(target=self._queue_worker, daemon=True)
            self._worker_thread.start()
            logger.info("Task Manager background queue worker started.")

    def stop(self) -> None:
        self._running = False
        self.cancel_all()

    def submit_task(
        self,
        goal: str,
        session_id: str = "default",
        progress_cb: Optional[Callable[[str, str], None]] = None,
        output_cb: Optional[Callable[[str], None]] = None,
        approval_cb: Optional[Callable[[str, Dict[str, Any]], bool]] = None
    ) -> ExecutionPlan:
        """Create and queue a new autonomous task."""
        plan = self.planner.create_plan(goal)
        storage.create_task(plan.plan_id, session_id, goal)

        executor = TaskExecutor(
            progress_callback=progress_cb,
            output_callback=output_cb,
            approval_callback=approval_cb
        )
        self.active_executors[plan.plan_id] = executor

        # Execute or queue
        self.task_queue.put((plan, executor, session_id))
        # Start a worker only in response to an explicit task submission.
        self.start()
        return plan

    def cancel_task(self, task_id: str) -> bool:
        if task_id in self.active_executors:
            self.active_executors[task_id].should_stop = True
            storage.update_task_status(task_id, "CANCELLED", summary="Cancelled by user")
            return True
        return False

    def cancel_all(self) -> None:
        for ex in self.active_executors.values():
            ex.should_stop = True

    def _queue_worker(self) -> None:
        while self._running:
            try:
                item = self.task_queue.get(timeout=1.0)
                plan, executor, session_id = item
                try:
                    executor.execute_plan(plan, session_id=session_id)
                except Exception as e:
                    logger.error("Error executing plan %s: %s", plan.plan_id, e, exc_info=True)
                    storage.update_task_status(plan.plan_id, "FAILED", error=str(e))
                finally:
                    self.task_queue.task_done()
                    self.active_executors.pop(plan.plan_id, None)
            except queue.Empty:
                continue
