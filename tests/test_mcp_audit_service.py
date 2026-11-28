"""Local audit trail: sanitization, bounded reads and human-controlled export."""

from __future__ import annotations

import json

from github_command_center.services.mcp_audit_service import AuditEntry, McpAuditService


def _entry(**overrides):
    values = {
        "tool": "gccc_fleet_apply",
        "client": "Claude Code",
        "outcome": "ok",
        "approval": "granted",
        "duration_ms": 12,
        "arguments": {"operation": "fetch", "path": "C:/src/demo"},
        "error": "",
    }
    values.update(overrides)
    return AuditEntry(timestamp="2026-11-28T12:00:00+00:00", **values)


def test_append_writes_sanitized_json_lines(tmp_path):
    service = McpAuditService(tmp_path / "nested" / "audit.jsonl")
    stored = service.append(
        _entry(
            arguments={
                "approval_token": "TOP-SECRET-TOKEN",
                "operation": "fetch",
                "note": "token=abcdefgh123456",
                "api_key": "supersecretvalue",
                "nested": {"password": "hunter2secret", "safe": "ok"},
                "items": ["ghp_abcdefghijklmnopqrstuvwx", "plain"],
            },
            error="Authorization: Bearer abcdefghijklmnopqrstuvwxyz",
        )
    )
    assert "approval_token" not in stored.arguments
    assert stored.arguments["note"] == "token=[redacted]"
    assert stored.arguments["api_key"] == "[redacted]"
    assert stored.arguments["nested"]["password"] == "[redacted]"
    assert "redacted" in stored.arguments["items"][0]
    assert "abcdefghijklmnopqrstuvwxyz" not in stored.error
    assert "[redacted]" in stored.error

    raw = (tmp_path / "nested" / "audit.jsonl").read_text(encoding="utf-8")
    assert "TOP-SECRET-TOKEN" not in raw
    assert "supersecretvalue" not in raw
    assert len(raw.splitlines()) == 1

    report = service.read()
    assert report.total == 1
    assert report.entries[0].tool == "gccc_fleet_apply"
    assert report.entries[0].client == "Claude Code"
    assert "1 local tool call(s)" in report.summary


def test_record_sets_timestamp_and_rejects_invalid_entries(tmp_path):
    service = McpAuditService(tmp_path / "audit.jsonl")
    entry = service.record(
        tool="gccc_fleet_grep",
        arguments={"pattern": "needle"},
        outcome="ok",
        approval="not_required",
        error="",
        duration_ms=3,
    )
    assert entry.timestamp
    assert service.read().entries[0].arguments == {"pattern": "needle"}
    try:
        service.append({"tool": ""})
    except ValueError:
        pass
    else:
        raise AssertionError("an entry without a tool name must be rejected")


def test_read_bounds_results_and_reports_unreadable_lines(tmp_path):
    path = tmp_path / "audit.jsonl"
    service = McpAuditService(path)
    for index in range(5):
        service.append(_entry(tool=f"tool-{index}"))
    path.write_text(
        path.read_text(encoding="utf-8") + "not json\n" + json.dumps({"error": "no tool"}) + "\n",
        encoding="utf-8",
    )
    report = service.read(limit=2)
    assert report.total == 5
    assert [item.tool for item in report.entries] == ["tool-3", "tool-4"]
    assert report.truncated is True
    assert len(report.issues) == 2
    assert "showing the latest 2" in report.summary
    assert "2 unreadable line(s)" in report.summary


def test_log_is_bounded_and_can_be_cleared_or_exported(tmp_path):
    service = McpAuditService(tmp_path / "audit.jsonl", max_entries=10)
    for index in range(15):
        service.append(_entry(tool=f"tool-{index}"))
    report = service.read(limit=20)
    assert report.total == 10
    assert report.entries[0].tool == "tool-5"

    target = service.export_to(tmp_path / "export" / "audit.json")
    document = json.loads(target.read_text(encoding="utf-8"))
    assert len(document["entries"]) == 10
    assert document["total"] == 10

    service.clear()
    assert service.read().total == 0
    assert not service.path.exists()


def test_missing_log_is_an_empty_report(tmp_path):
    report = McpAuditService(tmp_path / "missing.jsonl").read()
    assert report.total == 0
    assert report.entries == []
    assert report.issues == []
