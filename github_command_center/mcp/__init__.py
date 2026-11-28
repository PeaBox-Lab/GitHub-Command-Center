"""Local-first Model Context Protocol server for Git Command Center.

The server speaks newline-delimited JSON-RPC over stdio. It has no dependency
on the desktop UI, keeps all operations on the local machine and advertises
write-capable tools only when a human explicitly enables them.
"""

from __future__ import annotations

from .protocol import CURRENT_VERSION, SUPPORTED_VERSIONS, McpServer, McpTool
from .tools import ToolContext, build_tools

__all__ = [
    "CURRENT_VERSION",
    "SUPPORTED_VERSIONS",
    "McpServer",
    "McpTool",
    "ToolContext",
    "build_tools",
]
