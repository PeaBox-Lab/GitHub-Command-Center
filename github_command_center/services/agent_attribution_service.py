"""Attribute local commits to coding agents from trailers and bot authors.

Read-only and local-only: one ``git log`` per repository, with a short
``git show`` only for commits that look agent-authored. No forge call is made
and no branch is changed.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS

GitRunner = Callable[[Path, tuple[str, ...]], str]

RECORD_SEPARATOR = "\x1e"
FIELD_SEPARATOR = "\x1f"

TRAILER_RE = re.compile(
    r"^\s*(?:co-authored-by|generated-by|authored-by|assisted-by):\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
BOT_AUTHOR_RE = re.compile(
    r"\[bot\]|dependabot|renovate|github-actions|copilot|codex", re.IGNORECASE
)

AGENT_LABELS: tuple[tuple[str, str], ...] = (
    ("claude", "Claude Code"),
    ("anthropic", "Claude Code"),
    ("copilot", "Copilot"),
    ("cursor", "Cursor"),
    ("codex", "Codex"),
    ("openai", "Codex"),
    ("gemini", "Gemini"),
    ("aider", "Aider"),
    ("devin", "Devin"),
    ("dependabot", "Dependabot"),
    ("renovate", "Renovate"),
    ("github-actions", "GitHub Actions"),
)


def agent_label(value: str) -> str:
    """Turn an identity such as ``Claude <bot@anthropic.com>`` into a label."""
    text = re.sub(r"<[^>]*>", " ", value)
    text = re.sub(r"[\"']", " ", text).strip()
    lowered = text.casefold()
    for needle, label in AGENT_LABELS:
        if needle in lowered:
            return label
    return text or "Unknown agent"


@dataclass(slots=True)
class AgentCommit:
    sha: str
    date: str
    author: str
    subject: str
    agents: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AgentAttribution:
    repo: str
    name: str
    total_commits: int = 0
    agent_commits: int = 0
    percent: float = 0.0
    agents: list[str] = field(default_factory=list)
    files_touched: int = 0
    last_agent_commit: str = ""
    samples: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def summary(self) -> str:
        if self.error:
            return self.error
        if not self.agent_commits:
            return "No agent-authored commits in range"
        return f"{self.percent:.0f}% agent-authored by {', '.join(self.agents)}"


@dataclass(slots=True)
class AttributionReport:
    limit: int = 200
    repositories: list[AgentAttribution] = field(default_factory=list)

    @property
    def total_commits(self) -> int:
        return sum(item.total_commits for item in self.repositories)

    @property
    def agent_commits(self) -> int:
        return sum(item.agent_commits for item in self.repositories)

    @property
    def percent(self) -> float:
        if not self.total_commits:
            return 0.0
        return round(100 * self.agent_commits / self.total_commits, 1)

    @property
    def summary(self) -> str:
        return (
            f"{self.agent_commits} of {self.total_commits} commits agent-authored "
            f"({self.percent:.1f}%) across {len(self.repositories)} repositories"
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


class AgentAttributionService:
    def __init__(
        self,
        runner: GitRunner | None = None,
        *,
        inspector=None,
        max_workers: int = 8,
        limit: int = 200,
        max_file_lookups: int = 40,
    ) -> None:
        self._runner = runner or self._default_runner
        self._inspector = inspector
        self.max_workers = max(1, min(32, max_workers))
        self.limit = max(1, min(2000, limit))
        self.max_file_lookups = max(0, min(200, max_file_lookups))

    @staticmethod
    def _default_runner(path: Path, args: tuple[str, ...]) -> str:
        from .git_service import GitService

        return GitService(path).execute(*args, check=True).stdout

    @staticmethod
    def _parse_log(output: str) -> list[AgentCommit]:
        commits: list[AgentCommit] = []
        for record in output.split(RECORD_SEPARATOR):
            if not record.strip("\n"):
                continue
            fields = record.lstrip("\n").split(FIELD_SEPARATOR)
            if len(fields) < 5:
                continue
            sha, date, author, subject, body = fields[:5]
            agents = []
            for match in TRAILER_RE.finditer(body):
                label = agent_label(match.group(1))
                if label not in agents:
                    agents.append(label)
            if not agents and BOT_AUTHOR_RE.search(author):
                agents.append(agent_label(author))
            commits.append(
                AgentCommit(
                    sha=sha.strip(),
                    date=date.strip(),
                    author=author.strip(),
                    subject=subject.strip(),
                    agents=agents,
                )
            )
        return commits

    def analyze(self, path: str | Path, name: str = "") -> AgentAttribution:
        root = Path(path).expanduser().resolve()
        result = AgentAttribution(repo=str(root), name=name or root.name)
        if not root.is_dir():
            result.error = "Repository folder is unavailable"
            return result
        if not (root / ".git").exists():
            result.error = "Not a Git worktree"
            return result
        try:
            output = self._runner(
                root,
                (
                    "log",
                    f"--max-count={self.limit}",
                    "--date=short",
                    "--format=" + FIELD_SEPARATOR.join(("%H", "%ad", "%an", "%s", "%b")) + RECORD_SEPARATOR,
                ),
            )
        except HANDLED_EXCEPTIONS as exc:
            result.error = str(exc)
            return result
        commits = self._parse_log(output)
        result.total_commits = len(commits)
        agent_commits = [item for item in commits if item.agents]
        result.agent_commits = len(agent_commits)
        if agent_commits:
            result.percent = round(100 * len(agent_commits) / len(commits), 1)
            result.last_agent_commit = agent_commits[0].date
            result.samples = [f"{item.subject} ({item.agents[0]})" for item in agent_commits[:5]]
            seen: list[str] = []
            for commit in agent_commits:
                for agent in commit.agents:
                    if agent not in seen:
                        seen.append(agent)
            result.agents = sorted(seen)
            files: set[str] = set()
            for commit in agent_commits[: self.max_file_lookups]:
                try:
                    listed = self._runner(
                        root, ("show", "--pretty=format:", "--name-only", commit.sha)
                    )
                except HANDLED_EXCEPTIONS:
                    continue
                files.update(line.strip() for line in listed.splitlines() if line.strip())
            result.files_touched = len(files)
        return result

    def analyze_all(self, repositories: Iterable) -> AttributionReport:
        items = list(repositories)
        paths = [item if isinstance(item, (str, Path)) else item.path for item in items]
        names = ["" if isinstance(item, (str, Path)) else getattr(item, "name", "") for item in items]
        if not paths:
            return AttributionReport(limit=self.limit)
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [pool.submit(self.analyze, path, name) for path, name in zip(paths, names)]
            reports = [future.result() for future in as_completed(futures)]
        reports.sort(key=lambda item: (item.error != "", -item.percent, item.name.casefold()))
        return AttributionReport(limit=self.limit, repositories=reports)


__all__ = [
    "AGENT_LABELS",
    "AgentAttribution",
    "AgentAttributionService",
    "AgentCommit",
    "AttributionReport",
    "agent_label",
]
