"""Optional read-only observer for NVIDIA NOCA on its supported operator host.

This is a task-status adapter, not a controller. It never launches tasks,
sends actions, registers targets, starts sandboxes/services or grants approvals.
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import subprocess

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_STATES = {"planning":"starting", "running":"running", "pausing":"running",
           "awaiting_input":"awaiting_feedback", "paused":"paused",
           "interrupted":"interrupted", "succeeded":"completed",
           "failed":"failed", "stopped":"stopped", "starting":"starting",
           "awaiting_feedback":"awaiting_feedback", "completed":"completed"}

class NocaObserver:
    """Read persisted NOCA lifecycle status; disabled unless explicitly enabled."""
    def __init__(self, enabled: bool = False):
        self.enabled = enabled is True

    def inspect(self, sandbox: str, task_id: str) -> dict:
        if not self.enabled:
            return {"available": False, "reason": "disabled"}
        if not isinstance(sandbox, str) or not _ID.fullmatch(sandbox) or not isinstance(task_id, str) or not _ID.fullmatch(task_id):
            return {"available": False, "reason": "invalid_identifier"}
        if platform.system() not in {"Linux", "Darwin"}:
            return {"available": False, "reason": "unsupported_operator_platform"}
        executable = shutil.which("noca")
        if not executable:
            return {"available": False, "reason": "cli_not_installed"}
        args = [executable, "--output", "json", "task", "status", sandbox, "--task-id", task_id]
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=12, check=False, shell=False)
            if result.returncode != 0:
                return {"available": False, "reason": "status_failed"}
            data = json.loads(result.stdout)
            if not isinstance(data, dict):
                return {"available": False, "reason": "invalid_status"}
            record = data.get("task", data)
            if not isinstance(record, dict):
                return {"available": False, "reason": "invalid_status"}
            state = record.get("state") or record.get("status")
            if not isinstance(state, str) or state not in _STATES:
                return {"available": False, "reason": "unrecognized_state"}
            return {"available": True, "state": _STATES[state], "completion_verified": False}
        except (OSError, subprocess.TimeoutExpired, ValueError, UnicodeError):
            return {"available": False, "reason": "status_unavailable"}

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Inspect a separately configured NVIDIA NOCA task (read-only).")
    parser.add_argument("--enable", action="store_true", help="Explicitly allow one status lookup.")
    parser.add_argument("--sandbox", required=True)
    parser.add_argument("--task-id", required=True)
    opts = parser.parse_args(argv)
    outcome = NocaObserver(opts.enable).inspect(opts.sandbox, opts.task_id)
    print(json.dumps(outcome))
    return 0 if outcome.get("available") else 1

if __name__ == "__main__":
    raise SystemExit(main())
