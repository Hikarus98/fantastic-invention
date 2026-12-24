"""
MCP Manager for ARIA.
Discovers configured MCP servers, creates clients, and mounts tools into ARIA's ToolRegistry.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from aria.tools.registry import registry, ToolDefinition, RiskLevel
from .configuration import load_mcp_servers, MCPServerConfig
from .client import MCPClient

logger = logging.getLogger("aria.mcp.manager")


class MCPManager:
    """Manages MCP lifecycle and dynamic tool bridging."""

    def __init__(self):
        self.clients: Dict[str, MCPClient] = {}
        self.mounted_tools: Dict[str, str] = {}  # tool_name -> server_name

    def initialize(self) -> int:
        """Load configured MCP servers and discover their tools."""
        servers = load_mcp_servers()
        mounted_count = 0

        for name, config in servers.items():
            try:
                client = MCPClient(config)
                self.clients[name] = client
                tools = client.list_tools()

                for t in tools:
                    t_name = f"mcp_{name}_{t.get('name')}".lower()
                    desc = f"[MCP:{name}] {t.get('description', '')}"
                    params = t.get("inputSchema", {"type": "object", "properties": {}})

                    def make_invoker(cli, original_name):
                        return lambda **kwargs: cli.call_tool(original_name, kwargs)

                    tool_def = ToolDefinition(
                        name=t_name,
                        description=desc,
                        parameters=params,
                        func=make_invoker(client, t.get("name")),
                        risk_level=RiskLevel.CONFIRM_REQUIRED,
                        category="mcp"
                    )
                    registry.register_tool(tool_def)
                    self.mounted_tools[t_name] = name
                    mounted_count += 1
                logger.info("Connected to MCP server '%s' (%d tools discovered)", name, len(tools))
            except Exception as e:
                logger.warning("Could not initialize MCP server '%s': %s", name, e)

        return mounted_count


mcp_manager = MCPManager()
