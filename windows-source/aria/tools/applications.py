"""
Application Automation Subsystem for ARIA.
Discovers installed Windows applications dynamically via Registry and Start Menu,
launches applications, and controls software lifecycles.
"""

from __future__ import annotations

import logging
import os
import subprocess
import winreg
from pathlib import Path
from typing import Any, Dict, List, Optional

from .registry import registry, RiskLevel

logger = logging.getLogger("aria.tools.applications")

COMMON_APPS = {
    "firefox": ["firefox.exe", r"C:\Program Files\Mozilla Firefox\firefox.exe"],
    "chrome": ["chrome.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe"],
    "edge": ["msedge.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"],
    "vscode": ["code.cmd", "code.exe"],
    "terminal": ["wt.exe", "powershell.exe"],
    "explorer": ["explorer.exe"],
    "notepad": ["notepad.exe"],
    "premiere": ["Adobe Premiere Pro.exe", r"C:\Program Files\Adobe\Adobe Premiere Pro 2024\Adobe Premiere Pro.exe", r"C:\Program Files\Adobe\Adobe Premiere Pro 2025\Adobe Premiere Pro.exe"],
    "photoshop": ["Photoshop.exe", r"C:\Program Files\Adobe\Adobe Photoshop 2024\Photoshop.exe", r"C:\Program Files\Adobe\Adobe Photoshop 2025\Photoshop.exe"],
}


@registry.register(
    name="list_installed_applications",
    description="Discover installed applications registered in Windows Registry and Start Menu.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Optional search filter for application name"}
        }
    },
    risk_level=RiskLevel.SAFE,
    category="applications"
)
def list_installed_applications(query: Optional[str] = None) -> List[Dict[str, Any]]:
    apps = []
    seen = set()
    q_lower = query.lower() if query else None

    # Check Registry Uninstall keys
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")
    ]

    for root_key, subkey in reg_paths:
        try:
            with winreg.OpenKey(root_key, subkey) as key:
                num_subkeys = winreg.QueryInfoKey(key)[0]
                for i in range(num_subkeys):
                    try:
                        k_name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, k_name) as app_key:
                            name, _ = winreg.QueryValueEx(app_key, "DisplayName")
                            if not name or name in seen:
                                continue
                            if q_lower and q_lower not in name.lower():
                                continue
                            loc = ""
                            try: loc, _ = winreg.QueryValueEx(app_key, "InstallLocation")
                            except Exception: pass
                            apps.append({"name": name, "install_location": loc})
                            seen.add(name)
                    except Exception:
                        continue
        except Exception:
            continue

    return sorted(apps, key=lambda x: x["name"])[:60]


@registry.register(
    name="launch_application",
    description="Launch an installed Windows application or system executable.",
    parameters={
        "type": "object",
        "properties": {
            "app_name": {"type": "string", "description": "Name or executable of the application (e.g. 'firefox', 'code', 'explorer', 'notepad')"},
            "arguments": {"type": "string", "description": "Optional command-line arguments to pass"}
        },
        "required": ["app_name"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="applications"
)
def launch_application(app_name: str, arguments: Optional[str] = None) -> Dict[str, Any]:
    name_clean = app_name.lower().strip()
    cmd = None

    # Check known apps
    if name_clean in COMMON_APPS:
        for candidate in COMMON_APPS[name_clean]:
            if os.path.isabs(candidate) and os.path.exists(candidate):
                cmd = candidate
                break
            elif not os.path.isabs(candidate):
                cmd = candidate
                break

    if not cmd:
        cmd = app_name

    full_cmd = f'"{cmd}" {arguments}' if arguments else f'"{cmd}"'
    try:
        proc = subprocess.Popen(full_cmd, shell=True)
        return {
            "app_name": app_name,
            "pid": proc.pid,
            "status": "LAUNCHED",
            "command": full_cmd
        }
    except Exception as e:
        logger.error("Failed to launch application %s: %s", app_name, e)
        return {
            "app_name": app_name,
            "status": "FAILED",
            "error": str(e)
        }
