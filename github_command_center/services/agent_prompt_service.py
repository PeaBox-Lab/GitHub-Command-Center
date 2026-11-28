"""Local prompt recipes for agent workflows, with no secrets and no launch.

Prompts are stored in non-secret JSON next to the other GCC context files.
The service only renders text and previews a suggested argv command; it never
starts an agent, reads credentials or makes a network call.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS

SCHEMA_VERSION = 1

AGENT_COMMANDS: dict[str, tuple[str, ...]] = {
    "claude": ("claude", "-p", "{prompt}"),
    "copilot": ("copilot", "-p", "{prompt}"),
    "codex": ("codex", "exec", "{prompt}"),
    "gemini": ("gemini", "-p", "{prompt}"),
    "aider": ("aider", "--message", "{prompt}"),
    "cursor": ("cursor", "agent", "{prompt}"),
}

AGENT_LABELS: dict[str, str] = {
    "generic": "Any agent",
    **{key: key.title() for key in AGENT_COMMANDS},
}

PLACEHOLDER_RE = re.compile(r"\{\{(repo|branch|task|name)\}\}")


@dataclass(frozen=True, slots=True)
class AgentPrompt:
    name: str
    prompt: str
    agent: str = "generic"
    scope: str = ""
    tags: tuple[str, ...] = ()
    description: str = ""


class AgentPromptService:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path or Path.home() / ".gccc-agent-prompts.json")

    @staticmethod
    def validate(prompt: AgentPrompt) -> AgentPrompt:
        name = prompt.name.strip()
        if not name:
            raise ValueError("A prompt name is required")
        text = prompt.prompt.strip()
        if not text:
            raise ValueError("A prompt body is required")
        agent = prompt.agent.strip().casefold() or "generic"
        if agent not in AGENT_LABELS:
            raise ValueError(f"Unsupported agent: {prompt.agent}")
        scope = prompt.scope.strip()
        if scope:
            scope = str(Path(scope).expanduser().resolve())
        tags = tuple(dict.fromkeys(tag.strip() for tag in prompt.tags if tag.strip()))
        return AgentPrompt(name, text, agent, scope, tags, prompt.description.strip())

    @staticmethod
    def _from_dict(value: object) -> AgentPrompt | None:
        if not isinstance(value, dict) or not value.get("name"):
            return None
        raw_tags = value.get("tags", ())
        tags = tuple(str(tag) for tag in raw_tags) if isinstance(raw_tags, list) else ()
        return AgentPrompt(
            name=str(value["name"]),
            prompt=str(value["prompt"]),
            agent=str(value.get("agent", "generic")),
            scope=str(value.get("scope", "")),
            tags=tags,
            description=str(value.get("description", "")),
        )

    def load(self) -> list[AgentPrompt]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS:
            return []
        rows = data.get("prompts", []) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            return []
        prompts: list[AgentPrompt] = []
        for row in rows:
            candidate = self._from_dict(row)
            if candidate is None:
                continue
            try:
                prompts.append(self.validate(candidate))
            except ValueError:
                continue
        return self._sort(prompts)

    @staticmethod
    def _sort(prompts: Iterable[AgentPrompt]) -> list[AgentPrompt]:
        return sorted(
            prompts,
            key=lambda item: (bool(item.scope), item.name.casefold()),
        )

    def save(self, prompts: Iterable[AgentPrompt]) -> list[AgentPrompt]:
        clean = self._sort(self.validate(item) for item in prompts)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        document = {"version": SCHEMA_VERSION, "prompts": [asdict(item) for item in clean]}
        temporary.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.path)
        return clean

    def upsert(self, prompt: AgentPrompt) -> list[AgentPrompt]:
        clean = self.validate(prompt)
        key = (clean.name.casefold(), clean.scope.casefold())
        kept = [
            item
            for item in self.load()
            if (item.name.casefold(), item.scope.casefold()) != key
        ]
        kept.append(clean)
        return self.save(kept)

    def remove(self, name: str, scope: str = "") -> list[AgentPrompt]:
        key = (name.strip().casefold(), scope.strip().casefold())
        return self.save(
            item
            for item in self.load()
            if (item.name.casefold(), item.scope.casefold()) != key
        )

    def for_scope(self, repo: str = "") -> list[AgentPrompt]:
        wanted = str(Path(repo).expanduser().resolve()) if repo else ""
        return [
            item
            for item in self.load()
            if not item.scope or (wanted and item.scope == wanted)
        ]

    def export_to(self, target: str | Path) -> Path:
        destination = Path(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        document = {
            "version": SCHEMA_VERSION,
            "prompts": [asdict(item) for item in self.load()],
        }
        destination.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return destination

    def import_from(self, source: str | Path) -> list[AgentPrompt]:
        try:
            data = json.loads(Path(source).read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS as exc:
            raise ValueError(f"Could not read prompts: {exc}") from exc
        rows = data.get("prompts", []) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Prompt files must contain a JSON object with a prompts list")
        incoming: list[AgentPrompt] = []
        for row in rows:
            candidate = self._from_dict(row)
            if candidate is None:
                continue
            try:
                incoming.append(self.validate(candidate))
            except ValueError as exc:
                raise ValueError(f"Invalid prompt '{candidate.name}': {exc}") from exc
        merged = {
            (item.name.casefold(), item.scope.casefold()): item for item in self.load()
        }
        for item in incoming:
            merged[(item.name.casefold(), item.scope.casefold())] = item
        return self.save(merged.values())

    @staticmethod
    def render(
        prompt: AgentPrompt,
        *,
        repo: str = "",
        branch: str = "",
        task: str = "",
    ) -> str:
        values = {
            "repo": repo,
            "branch": branch,
            "task": task,
            "name": Path(repo).name if repo else "",
        }
        return PLACEHOLDER_RE.sub(lambda match: values[match.group(1)], prompt.prompt)

    @staticmethod
    def command_for(prompt: AgentPrompt, rendered: str) -> tuple[str, ...]:
        template = AGENT_COMMANDS.get(prompt.agent)
        if template is None:
            return ()
        return tuple(rendered if part == "{prompt}" else part for part in template)


__all__ = [
    "AGENT_COMMANDS",
    "AGENT_LABELS",
    "AgentPrompt",
    "AgentPromptService",
]
