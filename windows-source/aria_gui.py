"""
ARIA — Computer Use Assistant (Simple UI)
==========================================
A clean, easy-to-use desktop app for computer automation.

Pages:
  DESKTOP  - Click, scroll, type, hotkeys, window control
  APPS     - Launch installed applications
  FILES    - Search and read files
  SCREEN   - Capture screenshot + OCR
  COMMAND  - Natural language commands (English/Telugu)
  SYSTEM   - CPU/RAM/GPU/Ollama monitoring

Run:
    python aria_gui.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# --- Backend imports -------------------------------------------------------
try:
    from aria.tools.registry import registry
    from aria.config.settings import settings
    from aria.core.agent import agent as aria_agent
    from aria.voice.speech_output import speak
except Exception as _e:  # pragma: no cover
    print(f"⚠️  Some backend modules unavailable: {_e}")
    registry = None
    settings = None
    aria_agent = None
    speak = None

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QPushButton, QSplitter, QStackedWidget, QTextBrowser,
    QVBoxLayout, QWidget, QMessageBox,
)

# ---------------------------------------------------------------------------
# Theme — clean, friendly dark UI
# ---------------------------------------------------------------------------
C_BG = "#0f172a"          # background
C_PANEL = "#1e293b"       # card background
C_BORDER = "#334155"      # card border
C_TEXT = "#f8fafc"        # primary text
C_TEXT_DIM = "#94a3b8"    # secondary text
C_ACCENT = "#38bdf8"      # accent
C_SUCCESS = "#22c55e"     # success green
C_DANGER = "#ef4444"      # danger red
C_PRIMARY = "#6366f1"     # primary action
C_WARNING = "#f59e0b"     # warning amber

APP_STYLE = f"""
QMainWindow, QWidget {{
    background-color: {C_BG};
    color: {C_TEXT};
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
}}
QFrame#card {{
    background-color: {C_PANEL};
    border: 1px solid {C_BORDER};
    border-radius: 10px;
    padding: 16px;
}}
QFrame#sidebar {{
    background-color: {C_PANEL};
    border-right: 1px solid {C_BORDER};
    min-width: 210px;
    max-width: 220px;
}}
QLabel#title {{
    color: {C_ACCENT};
    font-size: 22px;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 12px 0;
}}
QLabel#subtitle {{
    color: {C_TEXT_DIM};
    font-size: 12px;
    letter-spacing: 0.5px;
}}
QLabel#section {{
    color: {C_ACCENT};
    font-size: 15px;
    font-weight: 700;
    margin-top: 12px;
    margin-bottom: 8px;
}}
QPushButton#nav {{
    background-color: transparent;
    color: {C_TEXT_DIM};
    border: none;
    border-left: 3px solid transparent;
    text-align: left;
    padding: 12px 16px;
    font-size: 13px;
    font-weight: 600;
    border-radius: 0 8px 8px 0;
}}
QPushButton#nav:hover {{
    background-color: rgba(99, 102, 241, 0.1);
    color: {C_TEXT};
    border-left: 3px solid {C_PRIMARY};
}}
QPushButton#nav_active {{
    background-color: rgba(99, 102, 241, 0.15);
    color: {C_TEXT};
    border-left: 3px solid {C_PRIMARY};
}}
QPushButton#btn {{
    background-color: {C_PANEL};
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 10px 16px;
    font-size: 12px;
    font-weight: 600;
    min-height: 36px;
}}
QPushButton#btn:hover {{
    border-color: {C_ACCENT};
    background-color: rgba(56, 189, 248, 0.08);
}}
QPushButton#btn_primary {{
    background-color: {C_PRIMARY};
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 10px 20px;
    font-weight: 700;
    min-height: 36px;
}}
QPushButton#btn_primary:hover {{
    background-color: #4f46e5;
}}
QPushButton#btn_danger {{
    background-color: transparent;
    color: {C_DANGER};
    border: 1px solid {C_DANGER};
    border-radius: 6px;
    padding: 10px 16px;
    font-weight: 600;
    min-height: 36px;
}}
QPushButton#btn_danger:hover {{
    background-color: rgba(239, 68, 68, 0.1);
}}
QPushButton#btn_quick {{
    background-color: {C_PANEL};
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 11px;
    font-weight: 600;
    min-height: 32px;
    text-align: left;
}}
QPushButton#btn_quick:hover {{
    border-color: {C_ACCENT};
    background-color: rgba(56, 189, 248, 0.08);
}}
QLineEdit#input, QTextBrowser#log {{
    background-color: #0b1120;
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 10px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 12px;
    selection-background-color: {C_PRIMARY};
}}
QLineEdit#input:focus {{
    border: 1px solid {C_PRIMARY};
}}
QListWidget {{
    background-color: #0b1120;
    color: {C_TEXT};
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 6px;
}}
QListWidget::item {{
    padding: 10px;
    border-bottom: 1px solid {C_BORDER};
    border-radius: 4px;
}}
QListWidget::item:selected {{
    background-color: {C_PRIMARY};
    color: #ffffff;
}}
QProgressBar {{
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    text-align: center;
    background-color: #0b1120;
    height: 20px;
}}
QProgressBar::chunk {{
    background-color: {C_ACCENT};
    border-radius: 6px;
}}
QCheckBox {{
    color: {C_TEXT_DIM};
    font-size: 12px;
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {C_BORDER};
    background-color: #0b1120;
}}
QCheckBox::indicator:checked {{
    background-color: {C_ACCENT};
    border: 1px solid {C_ACCENT};
}}
QSplitter::handle {{
    background-color: {C_BORDER};
    width: 2px;
}}
QStatusBar {{
    background-color: {C_PANEL};
    color: {C_TEXT_DIM};
    border-top: 1px solid {C_BORDER};
    font-size: 11px;
}}
"""


# ---------------------------------------------------------------------------
# Single-instance lock
# ---------------------------------------------------------------------------
LOCK_FILE = ROOT / ".aria_gui.lock"


def acquire_lock() -> bool:
    """Prevent multiple GUI instances from running simultaneously."""
    try:
        import msvcrt
        lock_path = str(LOCK_FILE)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_TRUNC)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        return True
    except Exception:
        return False


def release_lock() -> None:
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------
class HubSignals(QObject):
    log = Signal(str)
    status = Signal(str, str)
    tool_result = Signal(str, dict)
    system_stats = Signal(dict)
    voice_state = Signal(str)


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------
class ToolWorker(QRunnable):
    def __init__(self, tool_name: str, args: dict, signals: HubSignals):
        super().__init__()
        self.tool_name = tool_name
        self.args = args
        self.signals = signals
        self.approved_args = None

    def run(self):
        if registry is None:
            self.signals.log.emit("[!] ARIA tool registry not available.")
            return
        self.signals.log.emit(f"[>] {self.tool_name}")
        try:
            approved = self.approved_args is not None
            result = registry.execute(self.tool_name, self.approved_args if approved else self.args, user_approved=approved)
            self.signals.tool_result.emit(self.tool_name, result)
            if result.get("success"):
                self.signals.log.emit(f"[✓] {self.tool_name} completed")
            else:
                blocked = result.get("blocked", False)
                err = result.get("error", "")
                if blocked:
                    self.signals.log.emit(f"[🔒] {self.tool_name} blocked: {err}")
                else:
                    self.signals.log.emit(f"[✗] {self.tool_name} failed: {err}")
        except Exception as exc:
            self.signals.log.emit(f"[!] {self.tool_name} error: {exc}")


class InstructionWorker(QRunnable):
    def __init__(self, instruction: str, signals: HubSignals):
        super().__init__()
        self.instruction = instruction
        self.signals = signals

    def run(self):
        if aria_agent is None:
            self.signals.log.emit("[!] ARIA agent not available.")
            return
        self.signals.log.emit(f"[>] Processing: {self.instruction}")

        def prog(desc, status):
            self.signals.log.emit(f"[{status}] {desc}")

        def out(msg):
            self.signals.log.emit(msg)

        try:
            res = aria_agent.process_instruction(
                self.instruction,
                user_approved=False,
                progress_callback=prog,
                output_callback=out,
                spoken_response=False,
            )
            self.signals.log.emit(
                f"[✓] Task {res.get('status','UNKNOWN')} — {res.get('summary','')}")
        except Exception as exc:
            self.signals.log.emit(f"[!] Instruction failed: {exc}")


class SystemStatsWorker(QRunnable):
    def __init__(self, signals: HubSignals):
        super().__init__()
        self.signals = signals

    def _get_gpu_via_nvidia_smi(self):
        import subprocess
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5,
            )
            if result.returncode == 0:
                line = result.stdout.strip().split("\n")[0]
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    return {
                        "gpu_name": parts[0],
                        "gpu_load": float(parts[1]),
                        "gpu_mem_used": float(parts[2]),
                        "gpu_mem_total": float(parts[3]),
                    }
        except Exception:
            pass
        return None

    def run(self):
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=0.5)
            mem = psutil.virtual_memory()
            stats = {
                "cpu": cpu,
                "ram_percent": mem.percent,
                "ram_available_gb": round(mem.available / (1024 ** 3), 2),
                "ram_total_gb": round(mem.total / (1024 ** 3), 2),
            }
            gpu_found = False
            try:
                import GPUtil
                gpus = GPUtil.getGPUs()
                if gpus:
                    g = gpus[0]
                    stats["gpu_name"] = g.name
                    stats["gpu_load"] = round(g.load * 100, 1)
                    stats["gpu_mem_used"] = round(g.memoryUsed, 1)
                    stats["gpu_mem_total"] = round(g.memoryTotal, 1)
                    gpu_found = True
            except Exception:
                pass
            if not gpu_found:
                nv = self._get_gpu_via_nvidia_smi()
                if nv:
                    stats.update(nv)
                    gpu_found = True
            if not gpu_found:
                stats["gpu_name"] = "N/A"
                stats["gpu_load"] = "N/A"
                stats["gpu_mem_used"] = "?"
                stats["gpu_mem_total"] = "?"
            self.signals.system_stats.emit(stats)
        except Exception:
            self.signals.system_stats.emit({"cpu": "N/A", "ram_percent": "N/A"})


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------
class AriaComputerUseApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ARIA — Computer Use Assistant")
        self.resize(1400, 900)
        self.setStyleSheet(APP_STYLE)

        self.signals = HubSignals()
        self.pool = QThreadPool.globalInstance()

        self._build_ui()
        self._connect_signals()

        # Timers
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._refresh_stats)
        self.stats_timer.start(5000)
        self._refresh_stats()

    # -- UI construction ----------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(16, 18, 16, 18)
        sb.setSpacing(8)

        title = QLabel("△ ARIA")
        title.setObjectName("title")
        sb.addWidget(title)
        sub = QLabel("COMPUTER USE ASSISTANT")
        sub.setObjectName("subtitle")
        sb.addWidget(sub)
        sb.addSpacing(20)

        nav_items = [
            ("🖥️", "Desktop", 0),
            ("📱", "Apps", 1),
            ("📁", "Files", 2),
            ("📸", "Screen", 3),
            ("💬", "Command", 4),
            ("📊", "System", 5),
        ]
        self.nav_buttons = []
        for icon, label, idx in nav_items:
            btn = QPushButton(f"{icon}  {label}")
            btn.setObjectName("nav_active" if idx == 0 else "nav")
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.clicked.connect(lambda _, i=idx: self._switch_page(i))
            sb.addWidget(btn)
            self.nav_buttons.append(btn)

        sb.addStretch()

        # Status pills
        self.pill_ollama = QLabel("● Ollama: Checking…")
        self.pill_ollama.setObjectName("subtitle")
        sb.addWidget(self.pill_ollama)

        self.pill_api = QLabel("● API: Offline")
        self.pill_api.setObjectName("subtitle")
        sb.addWidget(self.pill_api)

        self.pill_voice = QLabel("● Voice: Idle")
        self.pill_voice.setObjectName("subtitle")
        sb.addWidget(self.pill_voice)

        root.addWidget(sidebar)

        # Main stack
        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_desktop())
        self.stack.addWidget(self._page_apps())
        self.stack.addWidget(self._page_files())
        self.stack.addWidget(self._page_screen())
        self.stack.addWidget(self._page_command())
        self.stack.addWidget(self._page_system())
        root.addWidget(self.stack, 1)

    def _card(self, title: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)
        t = QLabel(title)
        t.setObjectName("section")
        layout.addWidget(t)
        return card, layout

    # -- Page: Desktop ------------------------------------------------------
    def _page_desktop(self) -> QWidget:
        card, layout = self._card("Desktop Control")

        grid = QGridLayout()
        grid.setSpacing(12)

        # Click section
        click_card = QFrame()
        click_card.setObjectName("card")
        click_layout = QVBoxLayout(click_card)
        click_layout.setContentsMargins(14, 14, 14, 14)
        click_layout.setSpacing(10)
        click_layout.addWidget(QLabel("Mouse Click"))

        row1 = QHBoxLayout()
        self.in_click_x = QLineEdit(); self.in_click_x.setPlaceholderText("X")
        self.in_click_y = QLineEdit(); self.in_click_y.setPlaceholderText("Y")
        row1.addWidget(QLabel("X:"))
        row1.addWidget(self.in_click_x)
        row1.addWidget(QLabel("Y:"))
        row1.addWidget(self.in_click_y)
        b_click = QPushButton("Click"); b_click.setObjectName("btn_primary")
        b_click.clicked.connect(self._do_mouse_click)
        row1.addWidget(b_click)
        click_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.in_scroll = QLineEdit(); self.in_scroll.setPlaceholderText("e.g. 5 or -5")
        row2.addWidget(QLabel("Scroll:"))
        row2.addWidget(self.in_scroll)
        b_scroll = QPushButton("Scroll"); b_scroll.setObjectName("btn")
        b_scroll.clicked.connect(self._do_mouse_scroll)
        row2.addWidget(b_scroll)
        click_layout.addLayout(row2)
        grid.addWidget(click_card, 0, 0)

        # Keyboard section
        key_card = QFrame()
        key_card.setObjectName("card")
        key_layout = QVBoxLayout(key_card)
        key_layout.setContentsMargins(14, 14, 14, 14)
        key_layout.setSpacing(10)
        key_layout.addWidget(QLabel("Keyboard"))

        row3 = QHBoxLayout()
        self.in_type = QLineEdit(); self.in_type.setPlaceholderText("Text to type")
        b_type = QPushButton("Type"); b_type.setObjectName("btn_primary")
        b_type.clicked.connect(self._do_type)
        row3.addWidget(self.in_type, 1)
        row3.addWidget(b_type)
        key_layout.addLayout(row3)

        row4 = QHBoxLayout()
        self.in_hotkey = QLineEdit(); self.in_hotkey.setPlaceholderText("e.g. ctrl+c, alt+tab, win+e")
        b_hk = QPushButton("Hotkey"); b_hk.setObjectName("btn")
        b_hk.clicked.connect(self._do_hotkey)
        row4.addWidget(QLabel("Hotkey:"))
        row4.addWidget(self.in_hotkey, 1)
        row4.addWidget(b_hk)
        key_layout.addLayout(row4)
        grid.addWidget(key_card, 0, 1)

        # Windows section
        win_card = QFrame()
        win_card.setObjectName("card")
        win_layout = QVBoxLayout(win_card)
        win_layout.setContentsMargins(14, 14, 14, 14)
        win_layout.setSpacing(10)
        win_layout.addWidget(QLabel("Windows"))

        row5 = QHBoxLayout()
        self.in_win = QLineEdit(); self.in_win.setPlaceholderText("Window title substring")
        b_focus = QPushButton("Focus Window"); b_focus.setObjectName("btn_primary")
        b_focus.clicked.connect(self._do_focus_window)
        row5.addWidget(self.in_win, 1)
        row5.addWidget(b_focus)
        win_layout.addLayout(row5)

        row6 = QHBoxLayout()
        b_list = QPushButton("List Windows"); b_list.setObjectName("btn")
        b_list.clicked.connect(self._do_list_windows)
        b_inspect = QPushButton("Inspect UI"); b_inspect.setObjectName("btn")
        b_inspect.clicked.connect(self._do_inspect_ui)
        row6.addWidget(b_list)
        row6.addWidget(b_inspect)
        win_layout.addLayout(row6)
        grid.addWidget(win_card, 1, 0, 1, 2)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        layout.addLayout(grid)

        layout.addWidget(QLabel("Execution Log:"))
        self.log_desktop = QTextBrowser(); self.log_desktop.setObjectName("log")
        layout.addWidget(self.log_desktop, 1)

        w = QWidget(); w.setLayout(layout)
        return w

    def _do_mouse_click(self):
        try:
            x = int(self.in_click_x.text()) if self.in_click_x.text() else None
            y = int(self.in_click_y.text()) if self.in_click_y.text() else None
        except ValueError:
            self.log_desktop.append("[!] Invalid X/Y coordinates")
            return
        worker = ToolWorker("mouse_click", {"x": x, "y": y, "button": "left", "clicks": 1}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        worker.signals.tool_result.connect(
            lambda name, res: self.log_desktop.append(f"    → {json.dumps(res)[:200]}"))
        self._start_tool_worker(worker)

    def _do_mouse_scroll(self):
        try:
            clicks = int(self.in_scroll.text())
        except ValueError:
            self.log_desktop.append("[!] Invalid scroll amount")
            return
        worker = ToolWorker("mouse_scroll", {"clicks": clicks}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        self._start_tool_worker(worker)

    def _do_type(self):
        text = self.in_type.text()
        if not text:
            return
        worker = ToolWorker("keyboard_type", {"text": text, "use_clipboard": True}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        self.in_type.clear()
        self._start_tool_worker(worker)

    def _do_hotkey(self):
        keys = self.in_hotkey.text().strip()
        if not keys:
            return
        key_list = [k.strip() for k in keys.split("+")]
        worker = ToolWorker("keyboard_hotkey", {"keys": key_list}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        self.in_hotkey.clear()
        self._start_tool_worker(worker)

    def _do_focus_window(self):
        title = self.in_win.text().strip()
        if not title:
            return
        worker = ToolWorker("focus_window", {"title_query": title}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        self._start_tool_worker(worker)

    def _do_list_windows(self):
        worker = ToolWorker("list_windows", {}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        worker.signals.tool_result.connect(
            lambda name, res: self.log_desktop.append(
                f"    → {json.dumps(res.get('result', res) if isinstance(res, dict) else res)[:300]}"))
        self._start_tool_worker(worker)

    def _do_inspect_ui(self):
        worker = ToolWorker("inspect_ui_elements", {"depth": 3}, self.signals)
        worker.signals.log.connect(self.log_desktop.append)
        worker.signals.tool_result.connect(
            lambda name, res: self.log_desktop.append(
                f"    → Found {len(res.get('result', [])) if isinstance(res, dict) else 0} UI elements"))
        self._start_tool_worker(worker)

    # -- Page: Apps ----------------------------------------------------------
    def _page_apps(self) -> QWidget:
        card, layout = self._card("Applications")

        row = QHBoxLayout()
        self.in_app_search = QLineEdit(); self.in_app_search.setPlaceholderText("Search installed apps…")
        self.in_app_search.returnPressed.connect(self._do_list_apps)
        row.addWidget(self.in_app_search, 1)
        b_search = QPushButton("Search"); b_search.setObjectName("btn_primary")
        b_search.clicked.connect(self._do_list_apps)
        row.addWidget(b_search)
        layout.addLayout(row)

        self.list_apps = QListWidget()
        layout.addWidget(self.list_apps, 1)

        row2 = QHBoxLayout()
        self.in_launch = QLineEdit(); self.in_launch.setPlaceholderText("App name (e.g. firefox, notepad, code)")
        self.in_launch.returnPressed.connect(self._do_launch_app)
        row2.addWidget(self.in_launch, 1)
        b_launch = QPushButton("Launch"); b_launch.setObjectName("btn_primary")
        b_launch.clicked.connect(self._do_launch_app)
        row2.addWidget(b_launch)
        layout.addLayout(row2)

        self.log_apps = QTextBrowser(); self.log_apps.setObjectName("log")
        layout.addWidget(QLabel("Log:"))
        layout.addWidget(self.log_apps, 1)

        w = QWidget(); w.setLayout(layout)
        return w

    def _do_list_apps(self):
        query = self.in_app_search.text().strip() or None
        self.list_apps.clear()
        worker = ToolWorker("list_installed_applications", {"query": query}, self.signals)
        worker.signals.log.connect(self.log_apps.append)
        worker.signals.tool_result.connect(
            lambda name, res: self._populate_apps(res.get("result", []) if isinstance(res, dict) else []))
        self._start_tool_worker(worker)

    def _populate_apps(self, apps):
        self.list_apps.clear()
        for app in apps[:40]:
            name = app.get("name", "Unknown")
            loc = app.get("install_location", "")
            item = QListWidgetItem(f"{name}  [{loc}]" if loc else name)
            self.list_apps.addItem(item)

    def _do_launch_app(self):
        app_name = self.in_launch.text().strip()
        if not app_name:
            return
        worker = ToolWorker("launch_application", {"app_name": app_name}, self.signals)
        worker.signals.log.connect(self.log_apps.append)
        self.in_launch.clear()
        self._start_tool_worker(worker)

    # -- Page: Files ---------------------------------------------------------
    def _page_files(self) -> QWidget:
        card, layout = self._card("Files")

        row = QHBoxLayout()
        self.in_search_root = QLineEdit(); self.in_search_root.setPlaceholderText("Root path (e.g. C:\\Users\\username\\Desktop)")
        self.in_search_pat = QLineEdit(); self.in_search_pat.setPlaceholderText("Pattern (e.g. *.pdf, *.py)")
        self.in_search_pat.returnPressed.connect(self._do_search_files)
        row.addWidget(self.in_search_root, 1)
        row.addWidget(self.in_search_pat, 1)
        b_search = QPushButton("Search"); b_search.setObjectName("btn_primary")
        b_search.clicked.connect(self._do_search_files)
        row.addWidget(b_search)
        layout.addLayout(row)

        self.list_files = QListWidget()
        layout.addWidget(self.list_files, 1)

        row2 = QHBoxLayout()
        self.in_read = QLineEdit(); self.in_read.setPlaceholderText("File path to read")
        b_read = QPushButton("Read"); b_read.setObjectName("btn")
        b_read.clicked.connect(self._do_read_file)
        row2.addWidget(self.in_read, 1)
        row2.addWidget(b_read)
        layout.addLayout(row2)

        self.log_files = QTextBrowser(); self.log_files.setObjectName("log")
        layout.addWidget(QLabel("Log / Content:"))
        layout.addWidget(self.log_files, 1)

        w = QWidget(); w.setLayout(layout)
        return w

    def _do_search_files(self):
        root = self.in_search_root.text().strip()
        pat = self.in_search_pat.text().strip()
        if not root or not pat:
            self.log_files.append("[!] Root path and pattern required")
            return
        self.list_files.clear()
        worker = ToolWorker("search_files", {"root_path": root, "pattern": pat, "max_results": 30}, self.signals)
        worker.signals.log.connect(self.log_files.append)
        worker.signals.tool_result.connect(
            lambda name, res: self._populate_files(res.get("result", []) if isinstance(res, dict) else []))
        self._start_tool_worker(worker)

    def _populate_files(self, files):
        self.list_files.clear()
        for f in files:
            item = QListWidgetItem(f"{f.get('name','')}  ({f.get('size_bytes',0)} bytes)")
            item.setData(Qt.ItemDataRole.UserRole, f.get("path", ""))
            self.list_files.addItem(item)
        self.list_files.itemDoubleClicked.connect(self._on_file_double_click)

    def _on_file_double_click(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.in_read.setText(path)
            self._do_read_file()

    def _do_read_file(self):
        path = self.in_read.text().strip()
        if not path:
            return
        worker = ToolWorker("read_file", {"file_path": path, "max_lines": 100}, self.signals)
        worker.signals.log.connect(self.log_files.append)
        worker.signals.tool_result.connect(
            lambda name, res: self.log_files.append(
                f"    → Content:\n{res.get('result', {}).get('content', res)[:500]}"
                if isinstance(res, dict) else f"    → {res}"))
        self._start_tool_worker(worker)

    # -- Page: Screen --------------------------------------------------------
    def _page_screen(self) -> QWidget:
        card, layout = self._card("Screenshot & OCR")

        row = QHBoxLayout()
        b_snap = QPushButton("📸 Capture Screen"); b_snap.setObjectName("btn_primary")
        b_snap.clicked.connect(self._do_screenshot)
        row.addWidget(b_snap)
        b_ocr = QPushButton("🔍 OCR Last"); b_ocr.setObjectName("btn")
        b_ocr.clicked.connect(self._do_ocr)
        row.addWidget(b_ocr)
        row.addStretch()
        layout.addLayout(row)

        self.lbl_screenshot = QLabel("No screenshot captured yet.")
        self.lbl_screenshot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_screenshot.setStyleSheet(
            f"background-color: #0b1120; border: 1px solid {C_BORDER}; border-radius: 8px;")
        self.lbl_screenshot.setMinimumSize(640, 360)
        layout.addWidget(self.lbl_screenshot, 1)

        self.log_screenshot = QTextBrowser(); self.log_screenshot.setObjectName("log")
        self.log_screenshot.setMaximumHeight(150)
        layout.addWidget(QLabel("OCR / Info:"))
        layout.addWidget(self.log_screenshot)
        self._last_shot = None

        w = QWidget(); w.setLayout(layout)
        return w

    def _do_screenshot(self):
        worker = ToolWorker("capture_screenshot", {}, self.signals)
        worker.signals.log.connect(self.log_screenshot.append)
        worker.signals.tool_result.connect(self._on_screenshot_result)
        self._start_tool_worker(worker)

    def _on_screenshot_result(self, name, res):
        if isinstance(res, dict) and res.get("success"):
            result = res.get("result", {})
            path = result.get("screenshot_path", "")
            self._last_shot = path
            if path and Path(path).exists():
                pix = QPixmap(str(path))
                self.lbl_screenshot.setPixmap(
                    pix.scaled(640, 360, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation))
            w = result.get("width", "?"); h = result.get("height", "?")
            self.log_screenshot.append(f"[✓] Screenshot saved: {path} ({w}x{h})")
        else:
            self.log_screenshot.append(f"[✗] Screenshot failed: {res}")

    def _do_ocr(self):
        if not self._last_shot:
            self.log_screenshot.append("[!] No screenshot to OCR. Capture one first.")
            return
        worker = ToolWorker("ocr_screen", {"image_path": self._last_shot}, self.signals)
        worker.signals.log.connect(self.log_screenshot.append)
        self._start_tool_worker(worker)

    # -- Page: Command -------------------------------------------------------
    def _page_command(self) -> QWidget:
        card, layout = self._card("Natural Language Command")

        info = QLabel("Type a command in English or Telugu. ARIA will interpret it "
                      "using your selected AI provider; sensitive actions require approval.")
        info.setObjectName("subtitle")
        info.setWordWrap(True)
        layout.addWidget(info)

        self.chat_history = QTextBrowser(); self.chat_history.setObjectName("log")
        layout.addWidget(self.chat_history, 1)

        row = QHBoxLayout()
        self.input_cmd = QLineEdit(); self.input_cmd.setPlaceholderText(
            "e.g. Open Firefox, take a screenshot, list my windows, create a folder on Desktop")
        self.input_cmd.returnPressed.connect(self._send_command)
        row.addWidget(self.input_cmd, 1)
        b_send = QPushButton("Execute"); b_send.setObjectName("btn_primary")
        b_send.clicked.connect(self._send_command)
        row.addWidget(b_send)
        layout.addLayout(row)

        w = QWidget(); w.setLayout(layout)
        return w

    def _send_command(self):
        text = self.input_cmd.text().strip()
        if not text:
            return
        self.input_cmd.clear()
        self.chat_history.append(f'<span color="#f59e0b">[USER]</span> {text}')
        self.chat_history.append('<span color="#38bdf8">[ARIA]</span> processing…')

        worker = InstructionWorker(text, self.signals)
        worker.signals.log.connect(self.chat_history.append)
        self.pool.start(worker)

    # -- Page: System --------------------------------------------------------
    def _page_system(self) -> QWidget:
        card, layout = self._card("System Diagnostics")

        grid = QGridLayout()
        grid.setSpacing(12)

        self.lbl_cpu = QLabel("CPU: —")
        self.lbl_ram = QLabel("RAM: —")
        self.lbl_gpu = QLabel("GPU: —")
        self.lbl_vram = QLabel("VRAM: —")
        self.lbl_ollama = QLabel("Ollama: —")

        for lbl in (self.lbl_cpu, self.lbl_ram, self.lbl_gpu, self.lbl_vram, self.lbl_ollama):
            lbl.setObjectName("subtitle")

        grid.addWidget(self.lbl_cpu, 0, 0)
        grid.addWidget(self.lbl_ram, 0, 1)
        grid.addWidget(self.lbl_gpu, 1, 0)
        grid.addWidget(self.lbl_vram, 1, 1)
        grid.addWidget(self.lbl_ollama, 2, 0)

        layout.addLayout(grid)

        b_refresh = QPushButton("Refresh Now"); b_refresh.setObjectName("btn")
        b_refresh.clicked.connect(self._refresh_stats)
        layout.addWidget(b_refresh)
        provider_button = QPushButton("AI Provider / API Key")
        provider_button.clicked.connect(self._show_provider_settings)
        layout.addWidget(provider_button)

        layout.addStretch()

        w = QWidget(); w.setLayout(layout)
        return w

    def _start_tool_worker(self, worker):
        if registry is None:
            return
        tool = registry.get_tool(worker.tool_name)
        if tool is None:
            return
        if tool.risk_level.value == "CONFIRM_REQUIRED":
            from aria.core.approval import authorize_exact_action
            def review(name, arguments):
                safe_preview = dict(arguments)
                if "text" in safe_preview:
                    safe_preview["text"] = "<user-entered text>"
                message = "Allow this one action?\\n" + name + "\\n" + json.dumps(safe_preview, ensure_ascii=False)[:1000]
                return QMessageBox.question(self, "Confirm ARIA action", message) == QMessageBox.StandardButton.Yes
            snapshot = authorize_exact_action(worker.tool_name, worker.args, review)
            if snapshot is None:
                return
            worker.approved_args = snapshot
        self.pool.start(worker)

    def _show_provider_settings(self):
        if aria_agent is None:
            QMessageBox.warning(self, "AI Provider", "ARIA backend is unavailable.")
            return
        from aria.ui.provider_settings import ProviderSettingsDialog
        ProviderSettingsDialog(aria_agent, self).exec()

    # -- Helpers -------------------------------------------------------------
    def _switch_page(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == idx)
            btn.setObjectName("nav_active" if i == idx else "nav")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _connect_signals(self):
        self.signals.system_stats.connect(self._apply_system_stats)
        self.signals.voice_state.connect(self._apply_voice_state)

    def _refresh_stats(self):
        worker = SystemStatsWorker(self.signals)
        self.pool.start(worker)

    def _apply_system_stats(self, stats: dict):
        self.lbl_cpu.setText(f"CPU: {stats.get('cpu', 'N/A')}%")
        ram = stats.get('ram_percent', 'N/A')
        self.lbl_ram.setText(f"RAM: {ram}% ({stats.get('ram_available_gb','?')} / {stats.get('ram_total_gb','?')} GB)")
        gpu_load = stats.get('gpu_load', 'N/A')
        if isinstance(gpu_load, (int, float)):
            gpu_load = f"{gpu_load}%"
        self.lbl_gpu.setText(f"GPU: {stats.get('gpu_name','N/A')} ({gpu_load})")
        self.lbl_vram.setText(f"VRAM: {stats.get('gpu_mem_used','?')} / {stats.get('gpu_mem_total','?')} MiB")

        ollama_online = self._check_ollama()
        self.lbl_ollama.setText("Ollama: ONLINE" if ollama_online else "Ollama: OFFLINE")
        color = C_SUCCESS if ollama_online else C_DANGER
        self.pill_ollama.setText(f"● Ollama: {'ONLINE' if ollama_online else 'OFFLINE'}")
        self.pill_ollama.setStyleSheet(f"color: {color};")

    def _check_ollama(self) -> bool:
        try:
            base = settings.ollama_base_url if settings else "http://localhost:11434"
            req = urllib.request.Request(f"{base}/api/tags")
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode())
                return len(data.get("models", [])) > 0
        except Exception:
            return False

    def _apply_voice_state(self, state: str):
        colors = {
            "listening": (f"● Voice: Listening", C_SUCCESS),
            "speaking": (f"● Voice: Speaking", C_ACCENT),
            "idle": (f"● Voice: Idle", C_TEXT_DIM),
        }
        text, color = colors.get(state, colors["idle"])
        self.pill_voice.setText(text)
        self.pill_voice.setStyleSheet(f"color: {color};")


def main():
    # --- Single-instance enforcement ---------------------------------------
    if not acquire_lock():
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("ARIA — Already Running")
        msg.setText("ARIA Computer Use Assistant is already running.")
        msg.setInformativeText("Only one instance can run at a time.")
        msg.exec()
        sys.exit(1)

    try:
        app = QApplication.instance() or QApplication(sys.argv)
        font = QFont("Segoe UI", 11)
        app.setFont(font)
        window = AriaComputerUseApp()
        window.show()
        sys.exit(app.exec())
    finally:
        release_lock()


if __name__ == "__main__":
    main()
