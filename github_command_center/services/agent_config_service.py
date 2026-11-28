"""Detect local agent instruction files without running Git or a network call.

An "agent-enabled" repository simply has at least one recognized instruction
file or rules directory in its working tree. Detection is intentionally shallow,
read-only and fast enough for a large portfolio.
"""

from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AgentConfigRule:
    agent: str
    path: str
    kind: str = "file"  # file | dir
    description: str = ""


AGENT_CONFIG_RULES: tuple[AgentConfigRule, ...] = (
    AgentConfigRule("Agents", "AGENTS.md", description="Vendor-neutral agent instructions"),
    AgentConfigRule("Claude Code", "CLAUDE.md", description="Claude Code project memory"),
    AgentConfigRule("Claude Code", ".claude", "dir", "Claude Code settings and skills"),
    AgentConfigRule("Copilot", ".github/copilot-instructions.md", description="GitHub Copilot instructions"),
    AgentConfigRule("Cursor", ".cursorrules", description="Legacy Cursor rules"),
    AgentConfigRule("Cursor", ".cursor/rules", "dir", "Cursor rule files"),
    AgentConfigRule("Aider", "aider.conf.yml", description="Aider configuration"),
    AgentConfigRule("Aider", ".aider.conf.yml", description="Hidden Aider configuration"),
    AgentConfigRule("Gemini CLI", "GEMINI.md", description="Gemini CLI project context"),
    AgentConfigRule("Windsurf", ".windsurfrules", description="Windsurf rules"),
)


@dataclass(slots=True)
class AgentConfig:
    agent: str
    path: str
    kind: str
    description: str
    detail: str = ""


@dataclass(slots=True)
class AgentRepoReport:
    repo: str
    name: str
    enabled: bool = False
    configs: list[AgentConfig] = field(default_factory=list)
    agents: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def summary(self) -> str:
        if self.error:
            return self.error
        if not self.enabled:
            return "No agent instructions found"
        return ", ".join(self.agents)


@dataclass(slots=True)
class AgentScanReport:
    repositories: list[AgentRepoReport] = field(default_factory=list)

    @property
    def enabled_count(self) -> int:
        return sum(1 for item in self.repositories if item.enabled)

    @property
    def summary(self) -> str:
        counts = Counter(
            agent for item in self.repositories for agent in item.agents
        )
        detail = ", ".join(f"{name} {count}" for name, count in sorted(counts.items()))
        return (
            f"{self.enabled_count} of {len(self.repositories)} repositories agent-enabled"
            + (f" ({detail})" if detail else "")
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


class AgentConfigService:
    def __init__(self, *, max_workers: int = 8, rules=AGENT_CONFIG_RULES) -> None:
        self.max_workers = max(1, min(32, max_workers))
        self.rules = tuple(rules)

    def scan(self, path: str | Path, name: str = "") -> AgentRepoReport:
        root = Path(path).expanduser().resolve()
        report = AgentRepoReport(repo=str(root), name=name or root.name)
        if not root.is_dir():
            report.error = "Repository folder is unavailable"
            return report
        for rule in self.rules:
            candidate = root.joinpath(*Path(rule.path).parts)
            if not candidate.exists():
                continue
            detail = ""
            if rule.kind == "file" and candidate.is_file():
                try:
                    detail = f"{candidate.stat().st_size} bytes"
                except OSError:
                    detail = ""
            elif rule.kind == "dir" and candidate.is_dir():
                try:
                    count = sum(1 for child in candidate.iterdir() if child.is_file())
                    detail = f"{count} rule file{'s' if count != 1 else ''}"
                except OSError:
                    detail = ""
            report.configs.append(
                AgentConfig(
                    agent=rule.agent,
                    path=rule.path,
                    kind=rule.kind,
                    description=rule.description,
                    detail=detail,
                )
            )
        report.enabled = bool(report.configs)
        report.agents = sorted(dict.fromkeys(item.agent for item in report.configs))
        return report

    def scan_all(self, repositories) -> AgentScanReport:
        items = list(repositories)
        paths = [
            (item if isinstance(item, (str, Path)) else item.path)
            for item in items
        ]
        names = [
            "" if isinstance(item, (str, Path)) else getattr(item, "name", "")
            for item in items
        ]
        if not paths:
            return AgentScanReport()
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [
                pool.submit(self.scan, path, name) for path, name in zip(paths, names)
            ]
            reports = [future.result() for future in as_completed(futures)]
        reports.sort(key=lambda item: (not item.enabled, item.name.casefold()))
        return AgentScanReport(repositories=reports)


__all__ = [
    "AGENT_CONFIG_RULES",
    "AgentConfig",
    "AgentConfigRule",
    "AgentConfigService",
    "AgentRepoReport",
    "AgentScanReport",
]
