"""
Windows Desktop and UI Automation Subsystem for ARIA.
Provides mouse/keyboard control, window focus/management,
accessibility element inspection (UIA), and display scaling awareness.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import pyautogui
import pygetwindow as gw
import pyperclip
from .registry import registry, RiskLevel

logger = logging.getLogger("aria.tools.windows")

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


@registry.register(
    name="mouse_click",
    description="Click at specific (x, y) coordinates or active cursor position.",
    parameters={
        "type": "object",
        "properties": {
            "x": {"type": "integer", "description": "X coordinate in pixels"},
            "y": {"type": "integer", "description": "Y coordinate in pixels"},
            "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "Mouse button (default 'left')"},
            "clicks": {"type": "integer", "description": "Number of clicks (1 for single, 2 for double)"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def mouse_click(x: Optional[int] = None, y: Optional[int] = None, button: str = "left", clicks: int = 1) -> Dict[str, Any]:
    if x is not None and y is not None:
        pyautogui.moveTo(x, y, duration=0.2)
        pyautogui.click(x=x, y=y, button=button, clicks=clicks)
    else:
        pyautogui.click(button=button, clicks=clicks)
    pos = pyautogui.position()
    return {"clicked_at": [pos.x, pos.y], "button": button, "clicks": clicks}


@registry.register(
    name="mouse_scroll",
    description="Scroll the mouse wheel up or down.",
    parameters={
        "type": "object",
        "properties": {
            "clicks": {"type": "integer", "description": "Amount to scroll (positive for up, negative for down)"}
        },
        "required": ["clicks"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def mouse_scroll(clicks: int) -> Dict[str, Any]:
    pyautogui.scroll(clicks)
    return {"scrolled": clicks}


@registry.register(
    name="keyboard_type",
    description="Type text using simulated keyboard input or clipboard paste.",
    parameters={
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Text to type or paste"},
            "use_clipboard": {"type": "boolean", "description": "Paste via clipboard (recommended for special characters or long text)"}
        },
        "required": ["text"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def keyboard_type(text: str, use_clipboard: bool = True) -> Dict[str, Any]:
    if use_clipboard:
        old = pyperclip.paste()
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.1)
    else:
        pyautogui.write(text, interval=0.02)
    return {"typed_length": len(text)}


@registry.register(
    name="keyboard_hotkey",
    description="Send a keyboard shortcut combination (e.g. ['ctrl', 'c'], ['alt', 'f4'], ['enter']).",
    parameters={
        "type": "object",
        "properties": {
            "keys": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of key names to press in sequence (e.g. ['ctrl', 'shift', 'esc'])"
            }
        },
        "required": ["keys"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def keyboard_hotkey(keys: List[str]) -> Dict[str, Any]:
    pyautogui.hotkey(*keys)
    return {"hotkey": "+".join(keys)}


@registry.register(
    name="list_windows",
    description="List all active visible desktop windows with titles and coordinates.",
    parameters={"type": "object", "properties": {}},
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def list_windows() -> List[Dict[str, Any]]:
    windows = []
    for w in gw.getAllWindows():
        if w.title and w.visible and w.width > 50 and w.height > 50:
            windows.append({
                "title": w.title,
                "left": w.left,
                "top": w.top,
                "width": w.width,
                "height": w.height,
                "is_active": w.isActive,
                "is_maximized": w.isMaximized
            })
    return windows


@registry.register(
    name="focus_window",
    description="Activate and bring a window matching title substring to the foreground.",
    parameters={
        "type": "object",
        "properties": {
            "title_query": {"type": "string", "description": "Substring of window title to focus"}
        },
        "required": ["title_query"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def focus_window(title_query: str) -> Dict[str, Any]:
    q = title_query.lower()
    for w in gw.getAllWindows():
        if w.title and q in w.title.lower():
            try:
                if w.isMinimized:
                    w.restore()
                w.activate()
                time.sleep(0.2)
                return {"focused_title": w.title, "success": True}
            except Exception as e:
                logger.warning("Could not activate window '%s': %s", w.title, e)
    return {"focused_title": None, "success": False, "error": f"No window matching '{title_query}'"}


@registry.register(
    name="inspect_ui_elements",
    description="Inspect accessibility UI elements under the active window using Windows UI Automation.",
    parameters={
        "type": "object",
        "properties": {
            "depth": {"type": "integer", "description": "Maximum tree traversal depth (default 3)"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="desktop"
)
def inspect_ui_elements(depth: int = 3) -> List[Dict[str, Any]]:
    """Enumerate accessible UI Automation elements for semantic automation."""
    elements = []
    try:
        import uiautomation as auto
        root = auto.GetFocusedControl()
        if not root:
            root = auto.GetRootControl()

        def _traverse(ctrl, current_depth):
            if current_depth > depth or len(elements) > 40:
                return
            try:
                rect = ctrl.BoundingRectangle
                name = ctrl.Name
                c_type = ctrl.ControlTypeName
                if name or c_type in ("ButtonControl", "EditControl", "HyperlinkControl"):
                    elements.append({
                        "name": name,
                        "type": c_type,
                        "box": [rect.left, rect.top, rect.right, rect.bottom] if rect else None
                    })
                for child in ctrl.GetChildren():
                    _traverse(child, current_depth + 1)
            except Exception:
                pass

        _traverse(root, 1)
    except Exception as e:
        logger.debug("UIAutomation inspection unavailable: %s", e)
    return elements
