"""Command-line entry point for the local GCC MCP server."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .. import __version__
from ..services.mcp_audit_service import McpAuditService
from .protocol import McpServer, serve_stdio
from .tools import ToolContext, build_tools


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gccc-mcp",
        description="Serve Git Command Center tools over stdio using MCP. Local-only; no account required.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--root",
        action="append",
        dest="roots",
        metavar="FOLDER",
        help="Workspace root to scan. Repeat for multiple roots; defaults to GCC preferences.",
    )
    parser.add_argument(
        "--allow-writes",
        action="store_true",
        help="Register mutating tools. Each mutating call still needs a human-approved token.",
    )
    parser.add_argument(
        "--audit-log",
        metavar="FILE",
        help="Local JSON Lines audit file for tool calls. Defaults to ~/.gccc-mcp-audit.jsonl.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    context = ToolContext(roots=args.roots)
    audit = McpAuditService(args.audit_log)
    server = McpServer(build_tools(context, allow_writes=args.allow_writes), audit=audit.append)
    mode = "read-write (approval tokens required)" if args.allow_writes else "read-only"
    print(
        f"GCC MCP server {__version__} ready on stdio: {mode}. "
        f"All tools operate on this machine only. Local audit log: {audit.path}",
        file=sys.stderr,
    )
    serve_stdio(server)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["build_parser", "main"]
