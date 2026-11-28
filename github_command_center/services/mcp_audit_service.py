"""Local, append-only audit trail for MCP tool calls.

GCC writes one sanitized JSON line per tool call so a human can review what an
agent asked the local server to do. The log never leaves the machine, is not
telemetry and is not read unless the desktop viewer or an explicit tool call
asks for it. Approval tokens, obvious secrets and oversized values are removed
before anything is written.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .agent_session_service import redact

DEFAULT_AUDIT_PATH = Path.home() / ".gccc-mcp-audit.jsonl"
MAX_FILE_BYTES = 5_000_000
MAX_ARG_CHARS = 240
MAX_TEXT_CHARS = 400
SENSITIVE_KEYS = ("token", "secret", "password", "credential", "authorization", "api_key", "apikey")


def _clip(value: object, limit: int) -> str:
    return " ".join(str(value).split())[:limit]


def _sensitive(key: str) -> bool:
    name = key.casefold().replace("-", "_")
    return any(term in name for term in SENSITIVE_KEYS)


def _sanitize_value(value: object, depth: int = 0) -> object:
    if depth > 3:
        return "[clipped]"
    if isinstance(value, str):
        return redact(_clip(value, MAX_ARG_CHARS))
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return value
    if isinstance(value, dict):
        return {
            _clip(key, 60): ("[redacted]" if _sensitive(str(key)) else _sanitize_value(item, depth + 1))
            for key, item in list(value.items())[:24]
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item, depth + 1) for item in list(value)[:24]]
    return redact(_clip(value, MAX_ARG_CHARS))


def _sanitize_arguments(arguments: object) -> dict:
    if not isinstance(arguments, dict):
        return {}
    return {
        _clip(key, 60): ("[redacted]" if _sensitive(str(key)) else _sanitize_value(value))
        for key, value in list(arguments.items())[:40]
        if str(key).casefold() != "approval_token"
    }


@dataclass(slots=True)
class AuditEntry:
    timestamp: str
    tool: str
    client: str = "unknown"
    outcome: str = "ok"
    approval: str = "not_required"
    duration_ms: int = 0
    arguments: dict = field(default_factory=dict)
    error: str = ""

    @classmethod
    def from_dict(cls, value: object) -> AuditEntry | None:
        if not isinstance(value, dict):
            return None
        tool = str(value.get("tool") or "").strip()
        if not tool:
            return None
        arguments = value.get("arguments")
        return cls(
            timestamp=str(value.get("timestamp") or ""),
            tool=tool,
            client=str(value.get("client") or "unknown"),
            outcome=str(value.get("outcome") or "ok"),
            approval=str(value.get("approval") or "not_required"),
            duration_ms=max(0, int(value.get("duration_ms") or 0)),
            arguments=dict(arguments) if isinstance(arguments, dict) else {},
            error=str(value.get("error") or ""),
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class AuditReport:
    entries: list[AuditEntry] = field(default_factory=list)
    path: str = ""
    limit: int = 200
    total: int = 0
    truncated: bool = False
    issues: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        text = f"{self.total} local tool call(s) in {self.path or 'the audit log'}"
        if self.truncated:
            text += f"; showing the latest {len(self.entries)}"
        if self.issues:
            text += f"; {len(self.issues)} unreadable line(s)"
        return text

    def to_json(self) -> str:
        return json.dumps(
            {
                "summary": self.summary,
                "path": self.path,
                "total": self.total,
                "truncated": self.truncated,
                "issues": self.issues,
                "entries": [item.to_dict() for item in self.entries],
            },
            indent=2,
            ensure_ascii=False,
        )


class McpAuditService:
    """Append and read a bounded JSON Lines file under the user's control."""

    def __init__(self, path: str | Path | None = None, *, max_entries: int = 5000) -> None:
        self.path = Path(path or DEFAULT_AUDIT_PATH).expanduser()
        self.max_entries = max(10, min(100_000, int(max_entries)))
        self._lock = threading.Lock()

    def append(self, value: AuditEntry | dict) -> AuditEntry:
        source = value if isinstance(value, AuditEntry) else AuditEntry.from_dict(value)
        if source is None:
            raise ValueError("An audit entry needs a tool name")
        entry = AuditEntry(
            timestamp=_clip(source.timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds"), 60),
            tool=_clip(source.tool, 80),
            client=_clip(source.client, 80),
            outcome=_clip(source.outcome, 32),
            approval=_clip(source.approval, 32),
            duration_ms=max(0, int(source.duration_ms)),
            arguments=_sanitize_arguments(source.arguments),
            error=redact(_clip(source.error, MAX_TEXT_CHARS)),
        )
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")
            self._secure()
            self._trim()
        return entry

    def record(self, *, tool: str, arguments: object, outcome: str, approval: str, error: str, duration_ms: int, client: str = "unknown") -> AuditEntry:
        """Convenience wrapper for the MCP server's call boundary."""
        return self.append(
            AuditEntry(
                timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                tool=tool,
                client=client,
                outcome=outcome,
                approval=approval,
                duration_ms=duration_ms,
                arguments=dict(arguments) if isinstance(arguments, dict) else {},
                error=error,
            )
        )

    def read(self, limit: int = 200) -> AuditReport:
        limit = max(1, min(1000, int(limit)))
        report = AuditReport(path=str(self.path), limit=limit)
        with self._lock:
            if not self.path.exists():
                return report
            try:
                lines = self.path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeError) as exc:
                report.issues.append(f"Could not read the audit log: {exc}")
                return report
        entries: list[AuditEntry] = []
        for index, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, TypeError):
                report.issues.append(f"Line {index} is not valid JSON")
                continue
            entry = AuditEntry.from_dict(row)
            if entry is None:
                report.issues.append(f"Line {index} has no tool name")
                continue
            entries.append(entry)
        report.total = len(entries)
        report.truncated = len(entries) > limit
        report.entries = entries[-limit:]
        return report

    def clear(self) -> None:
        with self._lock:
            if self.path.exists():
                self.path.unlink()

    def export_to(self, target: str | Path) -> Path:
        destination = Path(target).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(self.read(limit=1000).to_json(), encoding="utf-8")
        return destination

    def _secure(self) -> None:
        try:
            os.chmod(self.path, 0o600)
        except (OSError, NotImplementedError, ValueError):
            pass

    def _trim(self) -> None:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            oversized = self.path.stat().st_size > MAX_FILE_BYTES
        except (OSError, UnicodeError):
            return
        if len(lines) <= self.max_entries and not oversized:
            return
        kept = lines[-self.max_entries :]
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text("\n".join(kept) + "\n", encoding="utf-8")
        temporary.replace(self.path)
        self._secure()


__all__ = [
    "DEFAULT_AUDIT_PATH",
    "AuditEntry",
    "AuditReport",
    "McpAuditService",
    "redact",
]
