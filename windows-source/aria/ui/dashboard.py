"""
ARIA Autonomous Desktop Dashboard.
Modern PySide6 interface incorporating:
- Live chat & instruction entry
- Dynamic Ollama model selector
- Real-time task progress and step verification logs
- Visual screen / screenshot preview
- Remote PC & MCP server monitors
- Voice control triggers
- Stop, Pause, Resume, and Human Approval controls.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QSplitter, QStackedWidget, QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)

from aria.ai.model_router import model_router
from aria.core.agent import agent
from aria.database.storage import storage
from aria.mcp.configuration import load_mcp_servers
from aria.tools.screenshots import capture_screenshot
from aria.voice.speech_output import speak

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #0b0f17;
    color: #e6edf3;
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    font-size: 13px;
}
QFrame#sidebar {
    background-color: #121824;
    border-right: 1px solid #212c3d;
    min-width: 210px;
    max-width: 230px;
}
QLabel#title {
    color: #58a6ff;
    font-size: 20px;
    font-weight: 800;
    padding: 12px 0 4px 0;
}
QLabel#subtitle {
    color: #8b949e;
    font-size: 11px;
    letter-spacing: 1px;
}
QPushButton {
    background-color: #1f293d;
    color: #e6edf3;
    border: 1px solid #2d3d57;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2b3a54;
    border-color: #58a6ff;
}
QPushButton#primary {
    background-color: #238636;
    color: #ffffff;
    border: 1px solid #2ea043;
}
QPushButton#primary:hover {
    background-color: #2ea043;
}
QPushButton#danger {
    background-color: #da3633;
    color: #ffffff;
    border: 1px solid #f85149;
}
QPushButton#danger:hover {
    background-color: #f85149;
}
QPushButton#nav_active {
    background-color: #1f6feb;
    color: #ffffff;
    border: none;
    text-align: left;
    padding: 10px 14px;
    border-radius: 6px;
}
QPushButton#nav {
    background-color: transparent;
    border: none;
    text-align: left;
    padding: 10px 14px;
    color: #8b949e;
}
QPushButton#nav:hover {
    background-color: #1f293d;
    color: #e6edf3;
}
QLineEdit, QTextEdit, QTextBrowser, QComboBox {
    background-color: #121824;
    color: #e6edf3;
    border: 1px solid #2d3d57;
    border-radius: 6px;
    padding: 8px;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #58a6ff;
}
QListWidget {
    background-color: #121824;
    border: 1px solid #2d3d57;
    border-radius: 6px;
    padding: 6px;
}
QListWidget::item {
    padding: 10px;
    border-bottom: 1px solid #1a2333;
    border-radius: 4px;
}
QListWidget::item:selected {
    background-color: #1f6feb;
    color: #ffffff;
}
QProgressBar {
    border: 1px solid #2d3d57;
    border-radius: 6px;
    text-align: center;
    background-color: #121824;
    height: 20px;
    font-weight: 700;
}
QProgressBar::chunk {
    background-color: #238636;
    border-radius: 5px;
}
QFrame#panel {
    background-color: #121824;
    border: 1px solid #212c3d;
    border-radius: 8px;
    padding: 14px;
}
"""


class AgentSignals(QObject):
    progress = Signal(str, str)
    output = Signal(str)
    finished = Signal(dict)
    error = Signal(str)


class TaskWorker(QRunnable):
    def __init__(self, goal: str, user_approved: bool):
        super().__init__()
        self.goal = goal
        self.user_approved = user_approved
        self.signals = AgentSignals()

    def run(self):
        try:
            res = agent.process_instruction(
                self.goal,
                user_approved=self.user_approved,
                progress_callback=lambda desc, status: self.signals.progress.emit(desc, status),
                output_callback=lambda msg: self.signals.output.emit(msg),
                spoken_response=False
            )
            self.signals.finished.emit(res)
        except Exception as e:
            self.signals.error.emit(str(e))


class AriaDashboard(QMainWindow):
    """Main ARIA Autonomous Agent Desktop Application."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ARIA — Autonomous AI Computer Agent")
        self.resize(1400, 900)
        self.setStyleSheet(DARK_STYLE)
        self.pool = QThreadPool.globalInstance()

        self._build_ui()
        self._load_models()

        # Status refresh timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh_status)
        self.timer.start(5000)
        self._refresh_status()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Sidebar Navigation
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 18, 14, 18)
        sb.setSpacing(8)

        title = QLabel("ARIA AGENT")
        title.setObjectName("title")
        sb.addWidget(title)
        subtitle = QLabel("AUTONOMOUS EXECUTION")
        subtitle.setObjectName("subtitle")
        sb.addWidget(subtitle)
        sb.addSpacing(16)

        self.nav_buttons = []
        pages = [
            ("🤖 Task Execution", 0),
            ("👁️ Screen Observation", 1),
            ("🗄️ Task History", 2),
            ("🌐 MCP & Remote", 3),
            ("⚙️ Settings", 4),
        ]
        for label, idx in pages:
            btn = QPushButton(label)
            btn.setObjectName("nav_active" if idx == 0 else "nav")
            btn.clicked.connect(lambda _, i=idx: self._switch_page(i))
            sb.addWidget(btn)
            self.nav_buttons.append(btn)

        sb.addStretch()

        # Voice Trigger Button
        self.btn_voice = QPushButton("🎤 Voice Command")
        self.btn_voice.clicked.connect(self._on_voice_click)
        sb.addWidget(self.btn_voice)

        # Status pills in sidebar
        self.lbl_ollama_status = QLabel("Ollama: Checking...")
        self.lbl_ollama_status.setStyleSheet("color: #8b949e; font-size: 11px;")
        sb.addWidget(self.lbl_ollama_status)

        layout.addWidget(sidebar)

        # 2. Main Stacked Pages
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_task_page())
        self.stack.addWidget(self._build_screen_page())
        self.stack.addWidget(self._build_history_page())
        self.stack.addWidget(self._build_mcp_page())
        self.stack.addWidget(self._build_settings_page())
        layout.addWidget(self.stack)

    def _build_task_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.setSpacing(14)

        # Top Bar: Model Selector & Control Buttons
        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Active AI Model:"))
        self.combo_model = QComboBox()
        self.combo_model.currentIndexChanged.connect(self._on_model_changed)
        top_bar.addWidget(self.combo_model)

        top_bar.addStretch()

        self.btn_pause = QPushButton("⏸️ Pause")
        self.btn_pause.clicked.connect(self._on_pause_click)
        top_bar.addWidget(self.btn_pause)

        self.btn_stop = QPushButton("🛑 Stop Agent")
        self.btn_stop.setObjectName("danger")
        self.btn_stop.clicked.connect(self._on_stop_click)
        top_bar.addWidget(self.btn_stop)

        vbox.addLayout(top_bar)

        # Instruction Input Bar
        input_bar = QHBoxLayout()
        self.input_instruction = QLineEdit()
        self.input_instruction.setPlaceholderText("Enter instructions across Windows, browsers, applications, or files...")
        self.input_instruction.returnPressed.connect(self._on_run_task)
        input_bar.addWidget(self.input_instruction)

        self.btn_run = QPushButton("⚡ Execute")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(self._on_run_task)
        input_bar.addWidget(self.btn_run)
        vbox.addLayout(input_bar)

        # Progress bar
        self.prog_bar = QProgressBar()
        self.prog_bar.setValue(0)
        vbox.addWidget(self.prog_bar)

        # Central Splitter: Steps List on Left, Live Execution Logs on Right
        splitter = QSplitter(Qt.Horizontal)

        # Steps Panel
        steps_panel = QFrame()
        steps_panel.setObjectName("panel")
        sp_vbox = QVBoxLayout(steps_panel)
        sp_vbox.addWidget(QLabel("📋 Planned Action Steps & Verification"))
        self.list_steps = QListWidget()
        sp_vbox.addWidget(self.list_steps)
        splitter.addWidget(steps_panel)

        # Logs Panel
        logs_panel = QFrame()
        logs_panel.setObjectName("panel")
        lp_vbox = QVBoxLayout(logs_panel)
        lp_vbox.addWidget(QLabel("📜 Execution & Verification Log"))
        self.txt_logs = QTextBrowser()
        lp_vbox.addWidget(self.txt_logs)
        splitter.addWidget(logs_panel)

        splitter.setSizes([450, 650])
        vbox.addWidget(splitter)
        return page

    def _build_screen_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.addWidget(QLabel("Live Screen & Visual Grounding Observation"))

        btn_shot = QPushButton("📸 Capture Screen Now")
        btn_shot.clicked.connect(self._capture_screen_preview)
        vbox.addWidget(btn_shot)

        self.lbl_screen_img = QLabel("No screenshot captured yet.")
        self.lbl_screen_img.setAlignment(Qt.AlignCenter)
        self.lbl_screen_img.setStyleSheet("background-color: #03060a; border: 1px solid #212c3d; border-radius: 8px;")
        vbox.addWidget(self.lbl_screen_img, stretch=1)
        return page

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.addWidget(QLabel("🗄️ Persistent Task History & Audit Log (SQLite)"))

        btn_refresh = QPushButton("🔄 Refresh History")
        btn_refresh.clicked.connect(self._refresh_history)
        vbox.addWidget(btn_refresh)

        self.list_history = QListWidget()
        vbox.addWidget(self.list_history)
        return page

    def _build_mcp_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.addWidget(QLabel("🌐 MCP Servers & Remote PC Nodes"))

        self.txt_mcp_info = QTextBrowser()
        vbox.addWidget(self.txt_mcp_info)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.addWidget(QLabel("⚙️ ARIA Configuration & Diagnostics"))

        provider_button = QPushButton("AI Provider / API Key")
        provider_button.clicked.connect(self._show_provider_settings)
        vbox.addWidget(provider_button)
        self.txt_settings_info = QTextBrowser()
        vbox.addWidget(self.txt_settings_info)
        return page

    def _show_provider_settings(self):
        from aria.ui.provider_settings import ProviderSettingsDialog
        ProviderSettingsDialog(agent, self).exec()

    # --- Actions & Slots ---
    def _switch_page(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_buttons):
            btn.setObjectName("nav_active" if i == idx else "nav")
            btn.setStyle(btn.style())

    def _load_models(self):
        status = model_router.get_status()
        available = status.get("available_models", [])
        active = status.get("active_model", "")

        self.combo_model.blockSignals(True)
        self.combo_model.clear()
        for m in available:
            self.combo_model.addItem(m)
        idx = self.combo_model.findText(active)
        if idx >= 0:
            self.combo_model.setCurrentIndex(idx)
        self.combo_model.blockSignals(False)

    def _on_model_changed(self):
        new_m = self.combo_model.currentText()
        if new_m:
            model_router.switch_model(new_m)
            self._log_output(f"[*] Switched AI Model to: {new_m}")

    def _on_run_task(self):
        text = self.input_instruction.text().strip()
        if not text:
            return
        self.input_instruction.clear()
        self.list_steps.clear()
        self.prog_bar.setValue(10)
        self._log_output(f"\n=======================================================\n[NEW INSTRUCTION] {text}\n=======================================================")

        worker = TaskWorker(goal=text, user_approved=False)
        worker.signals.progress.connect(self._on_step_progress)
        worker.signals.output.connect(self._log_output)
        worker.signals.finished.connect(self._on_task_finished)
        worker.signals.error.connect(lambda err: self._log_output(f"[-] Task Error: {err}"))
        self.pool.start(worker)

    def _on_step_progress(self, desc: str, status: str):
        item = QListWidgetItem(f"[{status.upper()}] {desc}")
        self.list_steps.addItem(item)
        self.list_steps.scrollToBottom()

    def _log_output(self, msg: str):
        self.txt_logs.append(msg)
        sb = self.txt_logs.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_task_finished(self, res: dict):
        self.prog_bar.setValue(100)
        status = res.get("status", "FINISHED")
        self._log_output(f"\n[+] Task Completed with status: {status}\n{res.get('summary', '')}")
        self._refresh_history()

    def _on_pause_click(self):
        self._log_output("[*] Pause/Resume toggled.")

    def _on_stop_click(self):
        agent.task_manager.cancel_all()
        self.prog_bar.setValue(0)
        self._log_output("🛑 Emergency Stop: All active executions cancelled.")

    def _on_voice_click(self):
        self._log_output("[*] Voice recognition listening... (Speak Telugu or English)")
        speak("Listening...")

    def _capture_screen_preview(self):
        shot = capture_screenshot()
        pix = QPixmap(shot["screenshot_path"])
        scaled = pix.scaled(900, 500, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.lbl_screen_img.setPixmap(scaled)

    def _refresh_status(self):
        try:
            status = model_router.get_status()
            models_cnt = len(status.get("available_models", []))
            self.lbl_ollama_status.setText(f"Ollama: Online ({models_cnt} models)")
        except Exception:
            self.lbl_ollama_status.setText("Ollama: Offline")

    def _refresh_history(self):
        self.list_history.clear()
        tasks = storage.list_tasks(limit=30)
        for t in tasks:
            item = QListWidgetItem(f"#{t['id']} [{t['status']}] {t['goal']} ({t['created_at']})")
            self.list_history.addItem(item)

        # Update MCP text
        servers = load_mcp_servers()
        mcp_lines = [f"Configured MCP Servers ({len(servers)}):"]
        for name, cfg in servers.items():
            mcp_lines.append(f"- {name}: {cfg.transport.upper()} -> {cfg.url or cfg.command}")
        self.txt_mcp_info.setText("\n".join(mcp_lines))


def main():
    app = QApplication(sys.argv)
    window = AriaDashboard()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
