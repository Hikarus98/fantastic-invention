"""
SQLite Storage Manager for ARIA.
Thread-safe database operations for task queues, conversations,
step auditing, and preferences.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from aria.config.settings import settings
from .schema import SCHEMA_SQL


class StorageManager:
    """Thread-safe SQLite storage repository."""

    _lock = threading.Lock()

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or settings.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                yield conn
        finally:
            conn.close()

    def init_db(self) -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.executescript(SCHEMA_SQL)
                conn.commit()

    # --- Conversations ---
    def add_message(self, session_id: str, role: str, content: str, tokens: int = 0) -> int:
        with self._lock:
            with self.get_connection() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO conversations (session_id, role, content, tokens_used) VALUES (?, ?, ?, ?)",
                    (session_id, role, content, tokens),
                )
                conn.commit()
                return cur.lastrowid

    def get_recent_messages(self, session_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM conversations WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            )
            rows = cur.fetchall()
            return [dict(r) for r in reversed(rows)]

    # --- Tasks ---
    def create_task(self, task_id: str, session_id: str, goal: str, priority: int = 1) -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO tasks (id, session_id, goal, status, priority) VALUES (?, ?, ?, 'PENDING', ?)",
                    (task_id, session_id, goal, priority),
                )
                conn.commit()

    def update_task_status(self, task_id: str, status: str, summary: Optional[str] = None, error: Optional[str] = None) -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    """UPDATE tasks 
                       SET status = ?, summary = COALESCE(?, summary), error_message = COALESCE(?, error_message),
                           updated_at = CURRENT_TIMESTAMP,
                           completed_at = CASE WHEN ? IN ('COMPLETED', 'FAILED', 'CANCELLED') THEN CURRENT_TIMESTAMP ELSE completed_at END
                       WHERE id = ?""",
                    (status, summary, error, status, task_id),
                )
                conn.commit()

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_tasks(self, limit: int = 50, status: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            if status:
                cur.execute("SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?", (status, limit))
            else:
                cur.execute("SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,))
            return [dict(r) for r in cur.fetchall()]

    # --- Task Steps ---
    def add_task_step(
        self,
        task_id: str,
        step_index: int,
        action: str,
        target: str = "",
        params: Optional[Dict[str, Any]] = None,
        status: str = "PENDING"
    ) -> int:
        params_str = json.dumps(params or {})
        with self._lock:
            with self.get_connection() as conn:
                cur = conn.cursor()
                cur.execute(
                    """INSERT INTO task_steps (task_id, step_index, action, target, params_json, status)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (task_id, step_index, action, target, params_str, status)
                )
                conn.commit()
                return cur.lastrowid

    def update_step_result(
        self,
        step_id: int,
        status: str,
        verification_status: str,
        result: Optional[Dict[str, Any]] = None,
        observation: str = "",
        screenshot_path: str = ""
    ) -> None:
        result_str = json.dumps(result or {})
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    """UPDATE task_steps
                       SET status = ?, verification_status = ?, result_json = ?,
                           observation_summary = ?, screenshot_path = ?, finished_at = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (status, verification_status, result_str, observation, screenshot_path, step_id)
                )
                conn.commit()

    def get_task_steps(self, task_id: str) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM task_steps WHERE task_id = ? ORDER BY step_index ASC", (task_id,))
            rows = cur.fetchall()
            steps = []
            for r in rows:
                d = dict(r)
                d["params"] = json.loads(d["params_json"]) if d["params_json"] else {}
                d["result"] = json.loads(d["result_json"]) if d["result_json"] else {}
                steps.append(d)
            return steps

    # --- Preferences ---
    def set_preference(self, key: str, value: str, category: str = "general") -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO user_preferences (key, value, category, updated_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP",
                    (key, value, category),
                )
                conn.commit()

    def get_preference(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT value FROM user_preferences WHERE key = ?", (key,))
            row = cur.fetchone()
            return row["value"] if row else default

    # --- Audit Logs ---
    def log_file_op(self, op_type: str, source: str, dest: Optional[str] = None, size: int = 0, status: str = "SUCCESS") -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO file_operations (op_type, source_path, dest_path, file_size, status) VALUES (?, ?, ?, ?, ?)",
                    (op_type, source, dest, size, status),
                )
                conn.commit()

    def log_browser_op(self, url: str, action: str, title: str = "", summary: str = "", screenshot: str = "", task_id: Optional[str] = None) -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO browser_history (task_id, url, title, action, result_summary, screenshot_path) VALUES (?, ?, ?, ?, ?, ?)",
                    (task_id, url, title, action, summary, screenshot),
                )
                conn.commit()

    def log_remote_task(self, host: str, action: str, payload: Dict[str, Any], status: str, response: str = "", task_id: Optional[str] = None) -> None:
        with self._lock:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO remote_tasks (remote_host, task_id, action, payload_json, status, response_summary) VALUES (?, ?, ?, ?, ?, ?)",
                    (host, task_id, action, json.dumps(payload), status, response),
                )
                conn.commit()


storage = StorageManager()
