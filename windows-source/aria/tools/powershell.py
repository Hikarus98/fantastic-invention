"""
PowerShell and System Execution Subsystem for ARIA.
Provides safe command execution, process monitoring, Python scripting,
and system status diagnostics.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import psutil
from typing import Any, Dict, List, Optional

from .registry import registry, RiskLevel

logger = logging.getLogger("aria.tools.powershell")

DANGEROUS_PATTERNS = [
    "format-volume", "remove-item -recurse", "del /s", "rmdir /s",
    "stop-computereboot", "diskpart", "bcdedit", "set-executionpolicy unrestricted",
    "net user", "reg delete"
]


def _is_dangerous(command: str) -> bool:
    cmd_lower = command.lower()
    return any(p in cmd_lower for p in DANGEROUS_PATTERNS)


@registry.register(
    name="powershell_execute",
    description="Execute a PowerShell command and capture stdout, stderr, and return code.",
    parameters={
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "The exact PowerShell command line string to run"},
            "timeout_seconds": {"type": "integer", "description": "Maximum seconds to wait (default 30)"}
        },
        "required": ["command"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="system"
)
def powershell_execute(command: str, timeout_seconds: int = 30) -> Dict[str, Any]:
    """Execute PowerShell command with safety and timeout checks."""
    if _is_dangerous(command):
        raise PermissionError(f"Command flagged as potentially destructive: {command}")

    ps_args = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy", "Bypass",
        "-Command", command
    ]

    try:
        proc = subprocess.run(
            ps_args,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            encoding="utf-8",
            errors="replace"
        )
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "success": proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout_seconds} seconds.",
            "success": False
        }


@registry.register(
    name="powershell_execute_dangerous",
    description="Execute potentially destructive or system-modifying PowerShell commands. Requires approval.",
    parameters={
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "The administrative or modifying PowerShell command to run"}
        },
        "required": ["command"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="system"
)
def powershell_execute_dangerous(command: str, timeout_seconds: int = 60) -> Dict[str, Any]:
    return powershell_execute(command, timeout_seconds=timeout_seconds)


@registry.register(
    name="get_system_status",
    description="Retrieve real-time system performance metrics including CPU, RAM, Disk, and battery.",
    parameters={"type": "object", "properties": {}},
    risk_level=RiskLevel.SAFE,
    category="system"
)
def get_system_status() -> Dict[str, Any]:
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(os.getenv("SystemDrive", "C:"))
    battery = psutil.sensors_battery()

    return {
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "cpu_count": psutil.cpu_count(logical=True),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_percent": mem.percent,
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_percent": disk.percent,
        "battery_percent": battery.percent if battery else None,
        "power_plugged": battery.power_plugged if battery else None,
    }


@registry.register(
    name="list_processes",
    description="List active running processes matching a name filter.",
    parameters={
        "type": "object",
        "properties": {
            "filter_name": {"type": "string", "description": "Optional substring to filter process names"}
        }
    },
    risk_level=RiskLevel.SAFE,
    category="system"
)
def list_processes(filter_name: Optional[str] = None) -> List[Dict[str, Any]]:
    results = []
    fn = filter_name.lower() if filter_name else None
    for p in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_info"]):
        try:
            info = p.info
            name = info["name"] or ""
            if fn and fn not in name.lower():
                continue
            mem_mb = round(info["memory_info"].rss / (1024 * 1024), 1) if info.get("memory_info") else 0
            results.append({
                "pid": info["pid"],
                "name": name,
                "status": info["status"],
                "memory_mb": mem_mb
            })
            if len(results) >= 50:
                break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return results


@registry.register(
    name="run_python_script",
    description="Execute a Python script or inline code snippet and capture output.",
    parameters={
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python source code string to execute"},
            "timeout_seconds": {"type": "integer", "description": "Timeout in seconds (default 30)"}
        },
        "required": ["code"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="system"
)
def run_python_script(code: str, timeout_seconds: int = 30) -> Dict[str, Any]:
    cmd = [sys.executable, "-c", code]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            encoding="utf-8",
            errors="replace"
        )
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "success": proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Python execution timed out after {timeout_seconds}s",
            "success": False
        }
