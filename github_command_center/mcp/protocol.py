"""Minimal stdio MCP server core using only the standard library.

Supports the stateless 2026-07-28 discovery RPC and the legacy initialize
handshake used by earlier clients. Tool results follow the MCP content shape;
tool failures are reported as result errors, not JSON-RPC errors.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable, TextIO

from .. import __version__
from ..core.error_boundary import HANDLED_EXCEPTIONS

SUPPORTED_VERSIONS = ("2026-07-28", "2025-11-25", "2025-06-18")
CURRENT_VERSION = SUPPORTED_VERSIONS[0]
LEGACY_VERSION = SUPPORTED_VERSIONS[1]
APPROVAL_SECONDS = 300
TOOL_EXCEPTIONS = HANDLED_EXCEPTIONS + (ArithmeticError, AttributeError)

CAPABILITIES = {
    "tools": {"listChanged": False},
    "resources": {},
    "prompts": {},
}
SERVER_INFO = {"name": "github-command-center", "version": __version__}
INSTRUCTIONS = (
    "GCC MCP is local-only. Read-only tools are always available. "
    "Mutating tools require --allow-writes and a per-call human approval token."
)


@dataclass(frozen=True, slots=True)
class McpTool:
    name: str
    title: str
    description: str
    input_schema: dict
    handler: Callable[[dict], object]
    read_only: bool = True
    annotations: dict | None = None

    def definition(self) -> dict:
        annotations = dict(self.annotations or {})
        annotations.setdefault("readOnlyHint", self.read_only)
        annotations.setdefault("destructiveHint", not self.read_only)
        annotations.setdefault("openWorldHint", False)
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": annotations,
        }


@dataclass(slots=True)
class PendingApproval:
    fingerprint: str
    expires_at: float


def complete(result: dict) -> dict:
    """Mark a JSON-RPC result as a complete, non-paginated response."""
    return {"resultType": "complete", **result}


def text_result(value: object, *, is_error: bool = False) -> dict:
    """Serialize a tool result into the MCP text content shape."""
    if isinstance(value, str):
        text = value
    else:
        text = json.dumps(value, indent=2, ensure_ascii=False, default=str)
    result = complete({"content": [{"type": "text", "text": text}]})
    if is_error:
        result["isError"] = True
    return result


def jsonrpc_error(request_id: object, code: int, message: str, data: object = None) -> dict:
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


class ToolRequestError(ValueError):
    """A malformed tool request that must be reported as a JSON-RPC error."""


class McpServer:
    """Dispatch JSON-RPC messages to a fixed, deterministic tool registry."""

    def __init__(
        self,
        tools: Iterable[McpTool],
        *,
        token_generator: Callable[[], str] | None = None,
        clock: Callable[[], float] | None = None,
        audit: Callable[[dict], object] | None = None,
    ) -> None:
        self._tools = {tool.name: tool for tool in tools}
        self._token_generator = token_generator or (lambda: secrets.token_urlsafe(24))
        self._clock = clock or time.monotonic
        self._audit = audit
        self._pending: dict[str, PendingApproval] = {}

    @property
    def tools(self) -> tuple[McpTool, ...]:
        return tuple(self._tools.values())

    @property
    def write_tools_enabled(self) -> bool:
        return any(not tool.read_only for tool in self._tools.values())

    def handle(self, message: object) -> dict | None:
        """Handle one decoded JSON-RPC message; notifications return None."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            return jsonrpc_error(None, -32600, "Invalid Request")
        request_id = message.get("id")
        method = message["method"]
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return jsonrpc_error(request_id, -32602, "Invalid params")
        if "id" not in message:
            self._notification(method)
            return None

        meta = params.get("_meta")
        if isinstance(meta, dict) and method not in ("server/discover", "initialize"):
            requested = str(meta.get("io.modelcontextprotocol/protocolVersion") or "")
            if requested and requested not in SUPPORTED_VERSIONS:
                return jsonrpc_error(
                    request_id,
                    -32022,
                    "Unsupported protocol version",
                    {"supported": list(SUPPORTED_VERSIONS), "requested": requested},
                )

        try:
            if method == "server/discover":
                result = self._discover()
            elif method == "initialize":
                result = self._initialize(params)
            elif method == "ping":
                result = complete({})
            elif method == "tools/list":
                result = self._list_tools()
            elif method == "tools/call":
                result = self._call_tool(params)
            elif method == "resources/list":
                result = complete({"resources": [], **self._empty_list()})
            elif method == "prompts/list":
                result = complete({"prompts": [], **self._empty_list()})
            else:
                return jsonrpc_error(request_id, -32601, f"Method not found: {method}")
        except ToolRequestError as exc:
            return jsonrpc_error(request_id, -32602, str(exc))
        except HANDLED_EXCEPTIONS as exc:
            return jsonrpc_error(request_id, -32603, str(exc))
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def _notification(self, method: str) -> None:
        """Accept lifecycle notifications without replying to them."""
        return None

    def _discover(self) -> dict:
        return complete(
            {
                "supportedVersions": list(SUPPORTED_VERSIONS),
                "capabilities": CAPABILITIES,
                "_meta": {"io.modelcontextprotocol/serverInfo": SERVER_INFO},
                "instructions": INSTRUCTIONS,
                "ttlMs": 3_600_000,
                "cacheScope": "public",
            }
        )

    def _initialize(self, params: dict) -> dict:
        requested = str(params.get("protocolVersion") or "")
        version = requested if requested in SUPPORTED_VERSIONS else LEGACY_VERSION
        return complete(
            {
                "protocolVersion": version,
                "capabilities": CAPABILITIES,
                "serverInfo": SERVER_INFO,
                "instructions": INSTRUCTIONS,
            }
        )

    def _list_tools(self) -> dict:
        return complete(
            {
                "tools": [tool.definition() for tool in self._tools.values()],
                "ttlMs": 3_600_000,
                "cacheScope": "public",
            }
        )

    @staticmethod
    def _empty_list() -> dict:
        return {"ttlMs": 3_600_000, "cacheScope": "public"}

    def _call_tool(self, params: dict) -> dict:
        name = str(params.get("name") or "")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        started = time.monotonic()
        outcome = "error"
        approval = "not_required"
        error = ""
        tool = None
        try:
            if not isinstance(arguments, dict):
                raise ToolRequestError("Tool arguments must be an object")
            tool = self._tools.get(name)
            if tool is None:
                raise ToolRequestError(f"Unknown tool: {name}")
            if not tool.read_only:
                approval = "granted" if str(arguments.get("approval_token") or "") else "required"
                pending = self._check_approval(tool, arguments)
                if pending is not None:
                    outcome = "approval_required"
                    error = pending["content"][0]["text"]
                    return pending
            result = text_result(tool.handler(arguments))
            if result.get("isError"):
                outcome = "error"
                error = result["content"][0]["text"]
            else:
                outcome = "ok"
            return result
        except ToolRequestError:
            error = "Invalid tool request"
            raise
        except TOOL_EXCEPTIONS as exc:  # A tool failure must not stop the server loop.
            error = str(exc)
            label = tool.title if tool is not None else "Tool"
            return text_result(f"{label} failed: {exc}", is_error=True)
        finally:
            self._record_audit(name, arguments, outcome, approval, error, started, params)

    def _record_audit(
        self,
        name: str,
        arguments: object,
        outcome: str,
        approval: str,
        error: str,
        started: float,
        params: dict,
    ) -> None:
        if self._audit is None:
            return
        meta = params.get("_meta")
        client = "unknown"
        if isinstance(meta, dict):
            info = meta.get("io.modelcontextprotocol/clientInfo")
            if isinstance(info, dict):
                client = str(info.get("name") or "unknown")[:80]
        try:
            self._audit(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "tool": name,
                    "client": client,
                    "outcome": outcome,
                    "approval": approval,
                    "duration_ms": int((time.monotonic() - started) * 1000),
                    "arguments": arguments if isinstance(arguments, dict) else {},
                    "error": error,
                }
            )
        except HANDLED_EXCEPTIONS as exc:
            print(f"GCC audit write failed: {exc}", file=sys.stderr)

    def _check_approval(self, tool: McpTool, arguments: dict) -> dict | None:
        clean = {key: value for key, value in arguments.items() if key != "approval_token"}
        fingerprint = hashlib.sha256(
            json.dumps({"tool": tool.name, "arguments": clean}, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        token = str(arguments.get("approval_token") or "")
        self._purge_expired()
        pending = self._pending.get(token)
        if pending is not None and pending.fingerprint == fingerprint:
            self._pending.pop(token, None)
            return None

        new_token = self._token_generator().strip() or "APPROVE"
        self._pending[new_token] = PendingApproval(fingerprint, self._clock() + APPROVAL_SECONDS)
        summary = json.dumps(clean, sort_keys=True, ensure_ascii=False, default=str)[:600]
        return text_result(
            "Human approval required.\n"
            f"Tool: {tool.name}\n"
            f"Arguments: {summary}\n"
            f"Approval token: {new_token}\n"
            f"Ask the human to review those arguments, then repeat the same call with approval_token='{new_token}'.\n"
            "The token is single-use and expires in five minutes.",
            is_error=True,
        )

    def _purge_expired(self) -> None:
        now = self._clock()
        expired = [token for token, pending in self._pending.items() if pending.expires_at <= now]
        for token in expired:
            self._pending.pop(token, None)


def serve_stdio(server: McpServer, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Serve newline-delimited JSON-RPC messages until stdin closes."""
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    for line in source:
        text = line.strip()
        if not text:
            continue
        try:
            message = json.loads(text)
        except ValueError:
            response: dict | None = jsonrpc_error(None, -32700, "Parse error")
        else:
            response = server.handle(message)
        if response is not None:
            sink.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            sink.flush()


__all__ = [
    "APPROVAL_SECONDS",
    "CAPABILITIES",
    "CURRENT_VERSION",
    "LEGACY_VERSION",
    "SERVER_INFO",
    "SUPPORTED_VERSIONS",
    "McpServer",
    "McpTool",
    "jsonrpc_error",
    "serve_stdio",
    "text_result",
]
