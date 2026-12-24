"""
MCP Server Configuration Parser for ARIA.
Supports standard mcp_config.json containing stdio and remote streamable HTTP servers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from aria.config.settings import settings


@dataclass
class MCPServerConfig:
    name: str
    transport: str  # 'http' or 'stdio'
    url: Optional[str] = None
    command: Optional[str] = None
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)


def load_mcp_servers(config_path: Optional[Path] = None) -> Dict[str, MCPServerConfig]:
    p = config_path or settings.mcp_config_path
    if not p.exists():
        # Only project-local or explicitly supplied configuration is eligible.
        return {}

    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}

    servers = {}
    mcp_map = data.get("mcpServers", {}) if isinstance(data, dict) else {}
    if not isinstance(mcp_map, dict):
        return {}
    for name, s_cfg in mcp_map.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(s_cfg, dict):
            continue
        if "url" in s_cfg or "serverUrl" in s_cfg:
            url = s_cfg.get("url") or s_cfg.get("serverUrl")
            servers[name] = MCPServerConfig(
                name=name,
                transport="http",
                url=url,
                headers=s_cfg.get("headers", {})
            )
        elif "command" in s_cfg:
            servers[name] = MCPServerConfig(
                name=name,
                transport="stdio",
                command=s_cfg.get("command"),
                args=s_cfg.get("args", []),
                env=s_cfg.get("env", {})
            )

    return servers
