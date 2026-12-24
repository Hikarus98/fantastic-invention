"""Helpers for keeping task contents out of routine diagnostic logs."""

from __future__ import annotations

from urllib.parse import urlsplit


def safe_action_type(action: object) -> str:
    """Return only the action discriminator, never its user-supplied values."""
    if not isinstance(action, dict):
        return "UNKNOWN"
    value = action.get("action", "UNKNOWN")
    if not isinstance(value, str):
        return "UNKNOWN"
    return "".join(ch for ch in value.upper()[:40] if ch.isalnum() or ch == "_") or "UNKNOWN"


def safe_origin(value: object) -> str:
    """Return scheme and host only, excluding credentials, path, query, and fragment."""
    if not isinstance(value, str):
        return "unknown-origin"
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return "unknown-origin"
        host = parts.hostname.encode("idna").decode("ascii")
        port = f":{parts.port}" if parts.port is not None else ""
        return f"{parts.scheme}://{host}{port}"
    except (ValueError, UnicodeError):
        return "unknown-origin"


def safe_error_type(error: object) -> str:
    """Return an exception class name without its potentially sensitive message."""
    return type(error).__name__
