"""
Model Context Protocol (MCP) Client for ARIA.
Implements MCP Streamable HTTP and Stdio transports, tool discovery,
and schema translation.
"""

from __future__ import annotations

import json
import logging
import subprocess
import urllib.request
import urllib.error
from typing import Any, Dict, List, Optional

from .configuration import MCPServerConfig

logger = logging.getLogger("aria.mcp.client")


class MCPClient:
    """Client for communicating with an individual MCP server."""

    def __init__(self, config: MCPServerConfig):
        self.config = config
        self._request_id = 0
        self._stdio_proc: Optional[subprocess.Popen] = None

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def list_tools(self) -> List[Dict[str, Any]]:
        """Request tools/list from MCP server."""
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/list",
            "params": {}
        }
        res = self._send_request(payload)
        if res and "result" in res:
            return res["result"].get("tools", [])
        return []

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Request tools/call from MCP server."""
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments
            }
        }
        res = self._send_request(payload)
        if res and "result" in res:
            return res["result"]
        elif res and "error" in res:
            raise RuntimeError(f"MCP tool error: {res['error']}")
        return {"content": [{"type": "text", "text": "No result returned"}]}

    def _send_request(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if self.config.transport == "http":
            return self._send_http(payload)
        elif self.config.transport == "stdio":
            return self._send_stdio(payload)
        return None

    def _send_http(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.config.url:
            return None

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "ARIA-MCP-Client/2.0"
        }
        headers.update(self.config.headers)

        req = urllib.request.Request(self.config.url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read().decode("utf-8")
                return json.loads(data) if data else None
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            logger.warning("MCP HTTP Error %d on %s: %s", e.code, self.config.name, err_body)
            return {"error": {"code": e.code, "message": err_body}}
        except Exception as e:
            logger.warning("MCP connection failed for %s: %s", self.config.name, e)
            return None

    def _send_stdio(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.config.command:
            return None

        try:
            if not self._stdio_proc or self._stdio_proc.poll() is not None:
                cmd = [self.config.command] + self.config.args
                self._stdio_proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=0
                )

            line = json.dumps(payload) + "\n"
            self._stdio_proc.stdin.write(line)
            self._stdio_proc.stdin.flush()

            resp_line = self._stdio_proc.stdout.readline()
            if resp_line:
                return json.loads(resp_line.strip())
        except Exception as e:
            logger.error("Stdio MCP communication failure for %s: %s", self.config.name, e)
        return None
