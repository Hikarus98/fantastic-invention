"""Schema validation for the guarded desktop action contract."""
from __future__ import annotations

import re


_ALLOWED_KEYS = {
    "enter", "tab", "esc", "escape", "space", "backspace", "delete", "up", "down",
    "left", "right", "home", "end", "pageup", "pagedown", *(f"f{i}" for i in range(1, 13)),
}
_ALLOWED_HOTKEYS = {
    ("ctrl", "a"), ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "z"),
    ("ctrl", "y"), ("ctrl", "f"), ("ctrl", "s"), ("ctrl", "o"), ("ctrl", "n"),
    ("ctrl", "t"), ("ctrl", "w"), ("ctrl", "shift", "n"), ("ctrl", "tab"),
    ("ctrl", "shift", "tab"), ("shift", "tab"), ("alt", "tab"),
    ("ctrl", "shift", "esc"), ("win", "e"), ("win", "d"), ("win", "shift", "s"),
}
_ALLOWED_OPERATIONS = {
    "click", "double_click", "right_click", "move", "type_text", "click_text",
    "type_into_control", "read_controls", "press_key", "hotkey", "scroll", "screenshot",
    "active_window", "window_resize", "window_move", "wait_for_window",
    "list_windows", "window_focus", "window_maximize", "window_minimize", "window_close",
    "clipboard_get", "clipboard_set", "dialog_action", "file_picker", "observe_state", "ocr_click",
}


def _text(value, limit):
    return re.sub(r"[\x00-\x1f\x7f]", " ", value).strip()[:limit] if isinstance(value, str) else ""


def _integer(raw, field, low, high, default=None):
    value = raw.get(field, default)
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not isinstance(value, int) and str(value).strip() != str(parsed):
        return None
    return parsed if low <= parsed <= high else None


def normalize_desktop_action(raw):
    """Return a canonical desktop action and no error, or None plus a safe reason."""
    if not isinstance(raw, dict):
        return None, "desktop action must be an object"

    # Support direct action names like DESKTOP_CLICK -> operation=click
    raw_action = str(raw.get("action", "")).upper()
    operation = _text(raw.get("operation", ""), 30).lower()
    if not operation and raw_action.startswith("DESKTOP_"):
        sub = raw_action[8:].lower()
        if sub in _ALLOWED_OPERATIONS:
            operation = sub
        elif sub == "type":
            operation = "type_text"
        elif sub == "press":
            operation = "press_key"
        elif sub == "window":
            operation = _text(raw.get("op", raw.get("sub_action", "window_focus")), 30).lower()
            if not operation.startswith("window_") and f"window_{operation}" in _ALLOWED_OPERATIONS:
                operation = f"window_{operation}"
        elif sub == "clipboard":
            operation = "clipboard_set" if "text" in raw else "clipboard_get"

    if operation not in _ALLOWED_OPERATIONS:
        return None, "unsupported desktop operation"
    out = {"action": "DESKTOP_CONTROL", "operation": operation}

    if operation in {"click", "double_click", "right_click", "move"}:
        x, y = _integer(raw, "x", 0, 32767), _integer(raw, "y", 0, 32767)
        if x is None or y is None:
            return None, "pointer actions need valid x and y coordinates"
        out.update(x=x, y=y)
    elif operation == "type_text":
        value = _text(raw.get("text", ""), 500)
        sensitive = re.search(r"(?i)\b(password|passwd|passcode|otp|one[- ]time code|cvv|security code|card number|api key|access token|secret)\s*(?:is|equals|:|=)\s*\S{2,}", value)
        if not value or sensitive:
            return None, "type_text requires ordinary non-credential text"
        out["text"] = value
    elif operation in {"click_text", "ocr_click"}:
        value = _text(raw.get("text", ""), 120)
        if not value:
            return None, f"{operation} needs the exact accessible control or text name"
        out["text"] = value
        if "fallback_ocr" in raw:
            out["fallback_ocr"] = bool(raw["fallback_ocr"])
    elif operation == "type_into_control":
        label = _text(raw.get("label", ""), 120)
        value = _text(raw.get("text", ""), 500)
        sensitive = re.search(r"(?i)\b(password|passwd|passcode|otp|one[- ]time code|cvv|security code|card number|api key|access token|secret)\s*(?:is|equals|:|=)\s*\S{2,}", value)
        private_label = re.search(r"(?i)\b(password|passwd|passcode|otp|one[- ]time code|cvv|security code|card number|api key|access token|secret)\b", label)
        if not label or not value or sensitive or private_label:
            return None, "type_into_control needs a named field and ordinary non-credential text"
        out.update(label=label, text=value)
    elif operation == "press_key":
        key = _text(raw.get("key", ""), 20).lower()
        if key not in _ALLOWED_KEYS:
            return None, "key is not in the desktop input allowlist"
        out["key"] = key
    elif operation == "hotkey":
        keys = raw.get("keys")
        if not isinstance(keys, list) or not 2 <= len(keys) <= 3:
            return None, "hotkey needs two or three keys"
        keys = [_text(key, 12).lower() for key in keys]
        canonical = tuple(sorted(keys, key=lambda key: (key not in {"ctrl", "alt", "shift", "win"}, key)))
        if canonical not in _ALLOWED_HOTKEYS:
            return None, "shortcut is not in the desktop hotkey allowlist"
        out["keys"] = keys
    elif operation == "scroll":
        direction = _text(raw.get("direction", ""), 8).lower()
        amount = _integer(raw, "amount", 1, 100, 3)
        if direction not in {"up", "down"} or amount is None:
            return None, "scroll needs direction up/down and amount from 1 to 100"
        out.update(direction=direction, amount=amount)
        if "x" in raw or "y" in raw:
            x, y = _integer(raw, "x", 0, 32767), _integer(raw, "y", 0, 32767)
            if x is None or y is None:
                return None, "positioned scroll needs valid x and y coordinates"
            out.update(x=x, y=y)
    elif operation in {"window_resize", "window_move", "wait_for_window", "window_focus", "window_maximize", "window_minimize", "window_close"}:
        title = _text(raw.get("title", raw.get("target", "")), 160)
        if not title and operation in {"window_resize", "window_move", "wait_for_window", "window_focus"}:
            return None, f"{operation} needs a window title"
        if title:
            out["title"] = title
        if operation == "window_resize":
            width, height = _integer(raw, "width", 100, 10000), _integer(raw, "height", 100, 10000)
            if width is None or height is None:
                return None, "window_resize needs width and height from 100 to 10000"
            out.update(width=width, height=height)
        elif operation == "window_move":
            x, y = _integer(raw, "x", -32768, 32767), _integer(raw, "y", -32768, 32767)
            if x is None or y is None:
                return None, "window_move needs valid x and y coordinates"
            out.update(x=x, y=y)
        elif operation == "wait_for_window":
            seconds = _integer(raw, "seconds", 1, 60, 5)
            if seconds is None:
                return None, "wait_for_window seconds must be from 1 to 60"
            out["seconds"] = seconds
    elif operation == "clipboard_set":
        value = _text(raw.get("text", ""), 5000)
        sensitive = re.search(r"(?i)\b(password|passwd|passcode|otp|one[- ]time code|cvv|security code|card number|api key|access token|secret)\s*(?:is|equals|:|=)\s*\S{2,}", value)
        if not value or sensitive:
            return None, "clipboard_set requires ordinary non-credential text"
        out["text"] = value
    elif operation == "dialog_action":
        btn = _text(raw.get("button", "Next"), 60)
        out["button"] = btn or "Next"
        if "title" in raw:
            out["title"] = _text(raw["title"], 160)
    elif operation == "file_picker":
        path = _text(raw.get("path", ""), 260)
        if not path:
            return None, "file_picker requires a destination file path"
        out["path"] = path
        picker_action = _text(raw.get("picker_action", raw.get("action", "save")), 20).lower()
        if picker_action in {"desktop_control", "desktop_file_picker"}:
            picker_action = "save"
        if picker_action not in {"open", "save"}:
            return None, "file_picker action must be open or save"
        out["picker_action"] = picker_action

    return out, None
