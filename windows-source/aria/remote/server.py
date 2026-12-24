"""
Remote ARIA Agent Server.
Listens for authenticated remote instructions from controller ARIA instances,
executing permitted actions, returning screenshots, and streaming execution logs.
"""

from __future__ import annotations

import base64
import json
import logging
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, Optional

from aria.config.settings import settings
from aria.tools.registry import registry
from .authentication import verify_auth_token, valid_secret_key

logger = logging.getLogger("aria.remote.server")


class RemoteAgentHandler(BaseHTTPRequestHandler):
    """HTTP request handler for secure remote ARIA control."""

    def do_POST(self):
        auth_header = self.headers.get("X-ARIA-Auth", "")
        content_len = int(self.headers.get("Content-Length", 0))
        body_bytes = self.rfile.read(content_len) if content_len > 0 else b""
        body_str = body_bytes.decode("utf-8", errors="replace")

        # 1. Authenticate Request
        if not verify_auth_token(auth_header, settings.remote_auth_key, payload=body_str):
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Unauthorized: Invalid or expired HMAC token"}).encode("utf-8"))
            return

        # 2. Route Endpoint
        path = self.path
        try:
            req_data = json.loads(body_str) if body_str else {}
        except Exception:
            req_data = {}

        if path == "/api/status":
            self._respond({"status": "ONLINE", "host": settings.remote_host, "port": settings.remote_port})
        elif path in ("/api/execute", "/api/screenshot"):
            # The remote request itself cannot grant local human approval.
            # Until separate local authorization is implemented, do not execute
            # remote commands or disclose screen contents.
            self._respond({"success": False, "error": "Remote execution and screenshots are disabled pending local authorization."}, status=403)
        else:
            self.send_response(404)
            self.end_headers()

    def _respond(self, data: Dict[str, Any], status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def log_message(self, format, *args):
        pass  # Clean output


class RemoteAriaServer:
    """Server daemon managing the remote agent listener."""

    def __init__(self, host: Optional[str] = None, port: Optional[int] = None):
        self.host = host or settings.remote_host
        self.port = port or settings.remote_port
        self.server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self.host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("Remote listener must remain loopback-only.")
        if not valid_secret_key(settings.remote_auth_key):
            raise ValueError("Remote listener requires an explicit strong key.")
        self.server = HTTPServer((self.host, self.port), RemoteAgentHandler)
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()
        logger.info("Remote ARIA Agent listening on %s:%d", self.host, self.port)

    def stop(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


remote_server = RemoteAriaServer()
