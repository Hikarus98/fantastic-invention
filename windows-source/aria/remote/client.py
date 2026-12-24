"""
Remote ARIA Controller Client.
Connects to remote ARIA agents, securely dispatches instructions,
fetches remote screenshots, and verifies status.
"""

from __future__ import annotations

import base64
import json
import logging
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, Optional

from aria.config.settings import settings
from aria.database.storage import storage
from aria.tools.registry import registry, RiskLevel
from .authentication import generate_auth_token

logger = logging.getLogger("aria.remote.client")


class RemoteAriaClient:
    """Client for controlling a remote ARIA agent node."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9443, auth_key: Optional[str] = None):
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("Remote client is loopback-only until secure transport is implemented.")
        self.host = host
        self.port = port
        self.auth_key = auth_key or settings.remote_auth_key
        self.base_url = f"http://{host}:{port}"

    def check_health(self) -> Dict[str, Any]:
        """Check if remote ARIA node is online."""
        try:
            return self._request("/api/status", {})
        except Exception as e:
            return {"status": "OFFLINE", "error": str(e)}

    def execute_remote_tool(self, tool_name: str, arguments: Dict[str, Any], user_approved: bool = False) -> Dict[str, Any]:
        """Execute a tool on the remote computer."""
        return {"success": False, "error": "Remote tool execution is disabled pending local authorization."}

    def get_remote_screenshot(self, save_path: Optional[str] = None) -> Dict[str, Any]:
        """Capture screenshot on the remote computer and download locally."""
        return {"success": False, "error": "Remote screenshots are disabled pending local authorization."}

    def _request(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}{endpoint}"
        body_str = json.dumps(data)
        token, _ = generate_auth_token(self.auth_key, payload=body_str)

        req = urllib.request.Request(
            url,
            data=body_str.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-ARIA-Auth": token,
                "User-Agent": "ARIA-Controller/2.0"
            }
        )

        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_data = resp.read().decode("utf-8")
            return json.loads(resp_data)


# --- Register Remote Tools into ARIA Registry ---

@registry.register(
    name="remote_control_execute",
    description="Execute an automation tool on a connected remote Windows computer.",
    parameters={
        "type": "object",
        "properties": {
            "remote_host": {"type": "string", "description": "IP address or hostname of the remote ARIA computer (default 127.0.0.1)"},
            "remote_port": {"type": "integer", "description": "Port of the remote ARIA computer (default 9443)"},
            "tool_name": {"type": "string", "description": "Name of the tool to execute on the remote computer"},
            "arguments": {"type": "object", "description": "Parameters for the tool"}
        },
        "required": ["tool_name"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="remote"
)
def tool_remote_execute(
    tool_name: str,
    remote_host: str = "127.0.0.1",
    remote_port: int = 9443,
    arguments: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    client = RemoteAriaClient(host=remote_host, port=remote_port)
    return client.execute_remote_tool(tool_name, arguments or {})


@registry.register(
    name="remote_control_screenshot",
    description="Capture and download a live screenshot from a connected remote computer.",
    parameters={
        "type": "object",
        "properties": {
            "remote_host": {"type": "string", "description": "IP or hostname of remote computer"},
            "remote_port": {"type": "integer", "description": "Port (default 9443)"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="remote"
)
def tool_remote_screenshot(remote_host: str = "127.0.0.1", remote_port: int = 9443) -> Dict[str, Any]:
    client = RemoteAriaClient(host=remote_host, port=remote_port)
    return client.get_remote_screenshot()
