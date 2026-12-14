"""Local-only visibility into recent coding-agent sessions from log files.

This service never inspects processes, runs Git or calls a forge. It tails known
local log formats, extracts a small amount of non-secret context and reports
where the log came from. A session being listed does not mean it is still
running; the panel reports last file activity, not live status.
"""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime
from itertools import islice
from pathlib import Path
from typing import Iterable, Iterator

from ..core.error_boundary import HANDLED_EXCEPTIONS

MAX_JSON_BYTES = 2_000_000
MAX_FILE_BYTES = 8_000_000
NESTED_KEYS = (
    "payload",
    "message",
    "session_meta",
    "metadata",
    "meta",
    "session",
    "data",
    "history",
    "messages",
)
TEXT_KEYS = (
    "text",
    "message",
    "content",
    "prompt",
    "input",
    "output",
    "summary",
    "title",
    "body",
    "history",
    "messages",
)
TIME_KEYS = ("timestamp", "created_at", "updated_at", "time", "date", "started_at")
PATH_KEYS = ("cwd", "directory", "repo", "repository", "workspace", "folder")
ID_KEYS = ("sessionId", "session_id", "id", "uuid", "conversation_id")

TOKEN_RE = re.compile(r"\b(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{12,}\b", re.IGNORECASE)
BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._-]{12,}\b", re.IGNORECASE)
KEY_SECRET_RE = re.compile(
    r"\b(token|api[_-]?key|password|secret|authorization)\s*[:=]\s*[\"']?([^\s\"',}]{6,})",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class AgentSessionSource:
    """A local log folder and the patterns used to find session files."""

    agent: str
    root: Path
    patterns: tuple[str, ...] = ("**/*.jsonl",)
    format: str = "jsonl"  # jsonl | json | text | auto
    max_files: int = 60


@dataclass(slots=True)
class AgentSession:
    agent: str
    session: str
    repo: str
    title: str
    last_activity: str
    events: int
    source: str
    path: str
    excerpt: str = ""
    modified: str = ""
    modified_epoch: float = 0.0

    @property
    def summary(self) -> str:
        return f"{self.repo} · {self.agent} · {self.last_activity}"


@dataclass(slots=True)
class SessionSourceReport:
    agent: str
    root: str
    files: int = 0
    sessions: int = 0
    error: str = ""


@dataclass(slots=True)
class AgentSessionReport:
    sessions: list[AgentSession] = field(default_factory=list)
    sources: list[SessionSourceReport] = field(default_factory=list)

    @property
    def summary(self) -> str:
        text = f"{len(self.sessions)} recent session(s) from {len(self.sources)} local source(s)"
        errors = sum(1 for item in self.sources if item.error)
        return text + (f"; {errors} source issue(s)" if errors else "")

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


def _clip(value: str, limit: int) -> str:
    return " ".join(str(value).split())[:limit]


def redact(text: str) -> str:
    """Mask obvious secrets that may appear in a local log excerpt."""
    value = BEARER_RE.sub("Bearer [redacted]", text)
    value = TOKEN_RE.sub("[redacted]", value)
    return KEY_SECRET_RE.sub(lambda match: f"{match.group(1)}=[redacted]", value)


def _iter_dicts(value: object, depth: int = 0) -> Iterator[dict]:
    if depth > 4 or not isinstance(value, dict):
        return
    yield value
    for key in NESTED_KEYS:
        child = value.get(key)
        if isinstance(child, dict):
            yield from _iter_dicts(child, depth + 1)


def _field(records: Iterable[dict], names: Iterable[str]) -> str:
    for record in records:
        for name in names:
            value = record.get(name)
            if isinstance(value, bool):
                continue
            if isinstance(value, str):
                found = _clip(value, 300)
                if found:
                    return found
            elif isinstance(value, (int, float)):
                return str(value)
    return ""


def _find_text(value: object, depth: int = 0) -> str:
    if depth > 4:
        return ""
    if isinstance(value, str):
        return _clip(value, 1000)
    if isinstance(value, dict):
        for key in TEXT_KEYS:
            if key in value:
                found = _find_text(value[key], depth + 1)
                if found:
                    return found
        for child in list(value.values())[:12]:
            found = _find_text(child, depth + 1)
            if found:
                return found
    elif isinstance(value, (list, tuple)):
        for child in value[:8]:
            found = _find_text(child, depth + 1)
            if found:
                return found
    return ""


def _is_user(record: dict) -> bool:
    role = _field([record], ("role", "type", "event", "source")).casefold()
    return "user" in role or role in ("human", "prompt")


def _format_time(epoch: float) -> str:
    try:
        return datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")
    except (OSError, ValueError, OverflowError):
        return ""


def _normalized(value: str) -> str:
    try:
        return str(Path(value).expanduser().resolve()).casefold()
    except HANDLED_EXCEPTIONS:
        return str(value).casefold()


class AgentSessionService:
    """Tail local agent logs from user-initiated scans only."""

    def __init__(
        self,
        *,
        home: str | Path | None = None,
        extra_roots: Iterable[str | Path] | None = None,
        sources: Iterable[AgentSessionSource] | None = None,
        max_files_per_source: int = 60,
        tail_lines: int = 30,
        max_message_chars: int = 280,
    ) -> None:
        self.home = Path(home or Path.home()).expanduser()
        self.extra_roots = [str(Path(item).expanduser()) for item in (extra_roots or ())]
        self._sources = list(sources) if sources is not None else None
        self.max_files_per_source = max(1, min(500, max_files_per_source))
        self.tail_lines = max(1, min(500, tail_lines))
        self.max_message_chars = max(40, min(2000, max_message_chars))

    def set_extra_roots(self, roots: Iterable[str | Path]) -> None:
        self.extra_roots = [str(Path(item).expanduser()) for item in roots if str(item).strip()]

    def default_sources(self, repositories: Iterable) -> list[AgentSessionSource]:
        known = [
            AgentSessionSource("Claude Code", self.home / ".claude" / "projects"),
            AgentSessionSource(
                "Codex",
                self.home / ".codex" / "sessions",
                patterns=("**/*.jsonl", "**/*.json"),
                format="auto",
            ),
            AgentSessionSource(
                "Copilot",
                self.home / ".copilot" / "session-state",
                patterns=("**/*.jsonl", "**/*.json"),
                format="auto",
            ),
            AgentSessionSource(
                "Gemini CLI",
                self.home / ".gemini" / "tmp",
                patterns=("**/chats/*.json",),
                format="json",
                max_files=40,
            ),
        ]
        for root in self.extra_roots:
            path = Path(root)
            known.append(
                AgentSessionSource(
                    f"Custom: {path.name or 'logs'}",
                    path,
                    patterns=("**/*.jsonl", "**/*.json", "**/*.md", "**/*.log"),
                    format="auto",
                    max_files=40,
                )
            )
        seen: set[str] = set()
        for item in repositories:
            repo_path = Path(item if isinstance(item, (str, Path)) else item.path).expanduser().resolve()
            key = str(repo_path).casefold()
            if key in seen:
                continue
            seen.add(key)
            known.append(
                AgentSessionSource(
                    "Aider",
                    repo_path,
                    patterns=(".aider.chat.history.md",),
                    format="text",
                    max_files=1,
                )
            )
        return known

    def scan_all(self, repositories: Iterable = (), *, sources: Iterable[AgentSessionSource] | None = None) -> AgentSessionReport:
        items = list(repositories)
        chosen = list(sources) if sources is not None else (self._sources or self.default_sources(items))
        sessions: list[AgentSession] = []
        source_reports: list[SessionSourceReport] = []
        for source in chosen:
            source_report, found = self._scan_source(source, items)
            source_reports.append(source_report)
            sessions.extend(found)
        sessions.sort(key=lambda item: item.modified_epoch, reverse=True)
        return AgentSessionReport(sessions=sessions, sources=source_reports)

    def _scan_source(
        self, source: AgentSessionSource, repositories: list
    ) -> tuple[SessionSourceReport, list[AgentSession]]:
        root = Path(source.root).expanduser()
        report = SessionSourceReport(agent=source.agent, root=str(root))
        if not root.is_dir():
            return report, []

        candidates: list[Path] = []
        seen: set[str] = set()
        remaining = source.max_files
        for pattern in source.patterns:
            if remaining <= 0:
                break
            try:
                matches = root.glob(pattern)
                for path in islice(matches, remaining):
                    key = str(path).casefold()
                    if key in seen:
                        continue
                    seen.add(key)
                    candidates.append(path)
                    remaining -= 1
            except HANDLED_EXCEPTIONS as exc:
                report.error = str(exc)
                break

        readable: list[tuple[float, Path, object]] = []
        for path in candidates:
            try:
                stat = path.stat()
                if not path.is_file() or stat.st_size > MAX_FILE_BYTES:
                    continue
            except HANDLED_EXCEPTIONS:
                continue
            readable.append((stat.st_mtime, path, stat))
        readable.sort(key=lambda item: item[0], reverse=True)

        sessions: list[AgentSession] = []
        for _epoch, path, stat_info in readable:
            session = self._read_session(path, source, stat_info, repositories)
            if session is not None:
                sessions.append(session)
        report.files = len(readable)
        report.sessions = len(sessions)
        return report, sessions

    def _read_session(self, path: Path, source: AgentSessionSource, stat: object, repositories: list) -> AgentSession | None:
        fmt = source.format.casefold()
        if fmt == "auto":
            fmt = {
                ".jsonl": "jsonl",
                ".json": "json",
                ".md": "text",
                ".txt": "text",
                ".log": "text",
            }.get(path.suffix.casefold(), "")
        records = self._records(path, fmt)
        if not records:
            return None

        nested = [item for record in records for item in _iter_dicts(record)]
        session_id = _field(nested, ID_KEYS) or path.stem
        cwd = _field(nested, PATH_KEYS)
        repo_name = self._match_repo(cwd, path, repositories)
        first = records[0] if _is_user(records[0]) else next((item for item in records if _is_user(item)), records[0])
        title = _clip(redact(_find_text(first)), self.max_message_chars) or f"{source.agent} session"
        excerpt = ""
        for record in reversed(records):
            text = _find_text(record)
            if text:
                excerpt = _clip(redact(text), self.max_message_chars)
                break
        modified = _format_time(float(getattr(stat, "st_mtime", 0.0)))
        activity = _field(nested, TIME_KEYS) or modified
        return AgentSession(
            agent=source.agent,
            session=_clip(session_id, 80),
            repo=repo_name,
            title=title,
            last_activity=activity,
            events=len(records),
            source=source.agent,
            path=str(path),
            excerpt=excerpt,
            modified=modified,
            modified_epoch=float(getattr(stat, "st_mtime", 0.0)),
        )

    def _records(self, path: Path, fmt: str) -> list[dict]:
        if fmt == "jsonl":
            records: list[dict] = []
            for line in self._tail_lines(path):
                try:
                    value = json.loads(line)
                except HANDLED_EXCEPTIONS:
                    continue
                if isinstance(value, dict):
                    records.append(value)
            return records
        if fmt == "json":
            try:
                with path.open("r", encoding="utf-8", errors="replace") as handle:
                    value = json.loads(handle.read(MAX_JSON_BYTES))
            except HANDLED_EXCEPTIONS:
                return []
            if isinstance(value, dict):
                return [value]
            if isinstance(value, list):
                return [item for item in value[-self.tail_lines :] if isinstance(item, dict)]
            return []
        if fmt == "text":
            return [{"role": "message", "text": line} for line in self._tail_lines(path)]
        return []

    def _tail_lines(self, path: Path) -> list[str]:
        buffer: deque[str] = deque(maxlen=self.tail_lines)
        try:
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    buffer.append(line)
        except HANDLED_EXCEPTIONS:
            return []
        return list(buffer)

    @staticmethod
    def _match_repo(cwd: str, path: Path, repositories: list) -> str:
        wanted = _normalized(cwd) if cwd else ""
        for item in repositories:
            repo_path = item if isinstance(item, (str, Path)) else getattr(item, "path", "")
            name = "" if isinstance(item, (str, Path)) else str(getattr(item, "name", "") or "")
            if not repo_path:
                continue
            root = _normalized(str(repo_path))
            if wanted and (wanted == root or wanted.startswith(root.rstrip("\\/") + "\\") or wanted.startswith(root.rstrip("\\/") + "/")):
                return name or Path(root).name
            if name and name.casefold() in str(path).casefold():
                return name
        return "Unassigned"


__all__ = [
    "AgentSession",
    "AgentSessionReport",
    "AgentSessionService",
    "AgentSessionSource",
    "SessionSourceReport",
    "redact",
]
