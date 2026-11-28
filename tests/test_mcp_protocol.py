"""Protocol behavior for the local MCP server."""

from __future__ import annotations

import io
import json

from github_command_center.mcp.protocol import (
    CURRENT_VERSION,
    McpServer,
    McpTool,
    jsonrpc_error,
    serve_stdio,
    text_result,
)


def _request(method, params=None, request_id=1):
    message = {"jsonrpc": "2.0", "method": method, "id": request_id}
    if params is not None:
        message["params"] = params
    return message


def _server(*, calls=None):
    calls = calls if calls is not None else []
    tools = [
        McpTool("read", "Read", "A safe tool", {"type": "object"}, lambda args: {"ok": True}),
        McpTool(
            "write",
            "Write",
            "A reviewed tool",
            {"type": "object"},
            lambda args: calls.append(args) or {"done": True},
            read_only=False,
        ),
    ]
    return McpServer(tools, token_generator=lambda: "TOKEN-1", clock=lambda: 100.0), calls


def test_discover_and_initialize_advertise_tools():
    server, _ = _server()
    discover = server.handle(_request("server/discover"))["result"]
    assert discover["resultType"] == "complete"
    assert CURRENT_VERSION in discover["supportedVersions"]
    assert discover["capabilities"]["tools"]["listChanged"] is False
    assert discover["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "github-command-center"
    assert "approval" in discover["instructions"].lower()

    initialize = server.handle(_request("initialize", {"protocolVersion": "2025-06-18"}))["result"]
    assert initialize["protocolVersion"] == "2025-06-18"
    assert initialize["serverInfo"]["name"] == "github-command-center"


def test_tools_list_is_deterministic_and_annotated():
    server, _ = _server()
    listed = server.handle(_request("tools/list"))["result"]["tools"]
    assert [item["name"] for item in listed] == ["read", "write"]
    assert listed[0]["annotations"]["readOnlyHint"] is True
    assert listed[1]["annotations"]["readOnlyHint"] is False
    assert listed[1]["annotations"]["destructiveHint"] is True
    assert server.handle(_request("tools/list"))["result"]["tools"] == listed


def test_empty_capability_lists_and_ping():
    server, _ = _server()
    assert server.handle(_request("resources/list"))["result"]["resources"] == []
    assert server.handle(_request("prompts/list"))["result"]["prompts"] == []
    assert server.handle(_request("ping"))["result"]["resultType"] == "complete"
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_read_tool_runs_without_approval():
    server, _ = _server()
    result = server.handle(_request("tools/call", {"name": "read", "arguments": {}}))["result"]
    assert json.loads(result["content"][0]["text"]) == {"ok": True}
    assert "isError" not in result


def test_write_tool_requires_single_use_human_approval():
    server, calls = _server()
    params = {"name": "write", "arguments": {"path": "demo"}}

    first = server.handle(_request("tools/call", params))["result"]
    assert first["isError"] is True
    text = first["content"][0]["text"]
    assert "Human approval required" in text
    assert "TOKEN-1" in text
    assert "path" in text
    assert calls == []

    approved = server.handle(_request("tools/call", {**params, "arguments": {"path": "demo", "approval_token": "TOKEN-1"}}))["result"]
    assert json.loads(approved["content"][0]["text"]) == {"done": True}
    assert calls == [{"path": "demo", "approval_token": "TOKEN-1"}]

    replay = server.handle(_request("tools/call", params))["result"]
    assert replay["isError"] is True
    assert "Human approval required" in replay["content"][0]["text"]


def test_approval_token_is_bound_to_arguments():
    server, calls = _server()
    server.handle(_request("tools/call", {"name": "write", "arguments": {"path": "one"}}))
    changed = server.handle(
        _request("tools/call", {"name": "write", "arguments": {"path": "two", "approval_token": "TOKEN-1"}})
    )["result"]
    assert changed["isError"] is True
    assert calls == []


def test_approval_token_expires():
    now = [100.0]
    calls = []
    tool = McpTool("write", "Write", "A reviewed tool", {"type": "object"}, lambda args: calls.append(args), read_only=False)
    server = McpServer([tool], token_generator=lambda: "TOKEN-1", clock=lambda: now[0])
    server.handle(_request("tools/call", {"name": "write", "arguments": {}}))
    now[0] += 301
    expired = server.handle(_request("tools/call", {"name": "write", "arguments": {"approval_token": "TOKEN-1"}}))["result"]
    assert expired["isError"] is True
    assert calls == []


def test_unknown_tool_bad_arguments_and_handler_errors():
    server, _ = _server()
    unknown = server.handle(_request("tools/call", {"name": "missing"}))["error"]
    assert unknown["code"] == -32602
    assert "Unknown tool" in unknown["message"]

    bad_arguments = server.handle(_request("tools/call", {"name": "read", "arguments": []}))["error"]
    assert bad_arguments["code"] == -32602

    broken = McpServer([McpTool("bad", "Bad", "Fails", {"type": "object"}, lambda args: 1 / 0)])
    failed = broken.handle(_request("tools/call", {"name": "bad"}))["result"]
    assert failed["isError"] is True
    assert "Bad failed" in failed["content"][0]["text"]


def test_invalid_jsonrpc_requests():
    server, _ = _server()
    assert server.handle({"jsonrpc": "2.0", "method": 3, "id": 1})["error"]["code"] == -32600
    assert server.handle(_request("no/such/method"))["error"]["code"] == -32601
    assert server.handle(_request("initialize", [], 2))["error"]["code"] == -32602
    unsupported = server.handle(
        _request("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "1900-01-01"}}, 3)
    )["error"]
    assert unsupported["code"] == -32022
    assert CURRENT_VERSION in unsupported["data"]["supported"]
    assert jsonrpc_error(7, -1, "nope")["id"] == 7


def test_text_result_serializes_scalars_and_errors():
    assert text_result("plain")["content"][0]["text"] == "plain"
    assert text_result("plain")["resultType"] == "complete"
    assert text_result(42)["content"][0]["text"] == "42"
    assert text_result("bad", is_error=True)["isError"] is True


def test_tool_calls_are_audited_with_outcome_and_client():
    records = []
    server, _ = _server()
    server._audit = records.append
    meta = {"_meta": {"io.modelcontextprotocol/clientInfo": {"name": "Claude Code"}}}
    params = {"name": "read", "arguments": {"path": "demo"}, **meta}
    server.handle(_request("tools/call", params))
    assert len(records) == 1
    assert records[0]["tool"] == "read"
    assert records[0]["client"] == "Claude Code"
    assert records[0]["outcome"] == "ok"
    assert records[0]["approval"] == "not_required"
    assert records[0]["duration_ms"] >= 0


def test_approval_decisions_and_failures_are_audited():
    records = []
    calls = []
    audited = McpServer(
        [
            McpTool("read", "Read", "Safe", {"type": "object"}, lambda args: {"ok": True}),
            McpTool("write", "Write", "Reviewed", {"type": "object"}, lambda args: calls.append(args) or {"done": True}, read_only=False),
        ],
        token_generator=lambda: "TOKEN-1",
        audit=records.append,
    )
    audited.handle(_request("tools/call", {"name": "write", "arguments": {"path": "demo"}}))
    assert records[-1]["outcome"] == "approval_required"
    assert records[-1]["approval"] == "required"
    assert records[-1]["error"]

    audited.handle(
        _request("tools/call", {"name": "write", "arguments": {"path": "demo", "approval_token": "TOKEN-1"}})
    )
    assert records[-1]["outcome"] == "ok"
    assert records[-1]["approval"] == "granted"

    audited.handle(_request("tools/call", {"name": "missing"}))
    assert records[-1]["tool"] == "missing"
    assert records[-1]["outcome"] == "error"

    broken = McpServer([McpTool("bad", "Bad", "Fails", {"type": "object"}, lambda args: 1 / 0)], audit=records.append)
    broken.handle(_request("tools/call", {"name": "bad"}))
    assert records[-1]["outcome"] == "error"
    assert "division by zero" in records[-1]["error"]


def test_audit_failure_does_not_break_a_tool_call(capsys):
    def broken_audit(_record):
        raise OSError("disk full")

    server, _ = _server()
    server._audit = broken_audit
    result = server.handle(_request("tools/call", {"name": "read"}))["result"]
    assert json.loads(result["content"][0]["text"]) == {"ok": True}
    assert "audit write failed" in capsys.readouterr().err


def test_serve_stdio_translates_lines_and_ignores_blank_lines():
    server, _ = _server()
    source = io.StringIO(
        "\n".join(
            [
                "",
                "not json",
                json.dumps(_request("ping", request_id=1)),
                json.dumps(_request("tools/call", {"name": "read"}, 2)),
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            ]
        )
    )
    sink = io.StringIO()
    serve_stdio(server, source, sink)
    responses = [json.loads(line) for line in sink.getvalue().splitlines()]
    assert len(responses) == 3
    assert responses[0]["error"]["code"] == -32700
    assert responses[1]["result"]["resultType"] == "complete"
    assert responses[2]["id"] == 2
