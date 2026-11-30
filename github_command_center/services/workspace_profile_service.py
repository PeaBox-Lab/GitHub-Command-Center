"""Portable workspace profiles for common repository contexts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkspaceProfile:
    name: str
    repository: str
    branch: str = ""
    note: str = ""


def resolved_repository_path(value: str | Path) -> str:
    """Return an absolute path string without changing filesystem contents."""
    try:
        return str(Path(value).expanduser().resolve())
    except (OSError, RuntimeError, TypeError, ValueError):
        return str(value)


def normalize_repository_path(value: str | Path) -> str:
    """Return a stable, case-insensitive key for comparing repository paths."""
    return resolved_repository_path(value).casefold()


def _profile_from_mapping(item: object) -> WorkspaceProfile | None:
    if not isinstance(item, dict):
        return None
    name = str(item.get("name") or "").strip()
    repository = str(item.get("repository") or "").strip()
    if not name or not repository:
        return None
    return WorkspaceProfile(
        name,
        repository,
        str(item.get("branch") or ""),
        str(item.get("note") or ""),
    )


class WorkspaceProfileService:
    def __init__(self, config_dir: Path | None = None):
        self.config_dir = Path(config_dir or Path.home() / ".github_command_center")
        self.path = self.config_dir / "workspace_profiles.json"

    def load(self) -> list[WorkspaceProfile]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            return []
        items = data if isinstance(data, list) else ()
        profiles = (_profile_from_mapping(item) for item in items)
        return [profile for profile in profiles if profile is not None]

    def save(self, profiles) -> list[WorkspaceProfile]:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps([asdict(profile) for profile in profiles], indent=2), encoding="utf-8")
        temporary.replace(self.path)
        return list(profiles)

    def upsert(self, profile: WorkspaceProfile) -> list[WorkspaceProfile]:
        profiles = [item for item in self.load() if item.name.casefold() != profile.name.casefold()]
        profiles.append(profile)
        profiles.sort(key=lambda item: item.name.casefold())
        return self.save(profiles)

    def remove(self, name: str) -> list[WorkspaceProfile]:
        profiles = [item for item in self.load() if item.name.casefold() != name.casefold()]
        return self.save(profiles)

    def export_to(self, target: str | Path) -> None:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([asdict(profile) for profile in self.load()], indent=2), encoding="utf-8")

    def import_from(self, source: str | Path, *, replace: bool = False) -> list[WorkspaceProfile]:
        """Import profiles without deleting unrelated local profiles by default.

        ``replace=True`` is destructive and must only be used after an explicit
        human decision. Duplicate names are updated by the imported entry.
        """
        data = json.loads(Path(source).read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("Profile file must contain a JSON list.")
        incoming = [
            profile
            for profile in (_profile_from_mapping(item) for item in data)
            if profile is not None
        ]
        if replace:
            profiles = list(incoming)
        else:
            by_name = {profile.name.casefold(): profile for profile in self.load()}
            for profile in incoming:
                by_name[profile.name.casefold()] = profile
            profiles = list(by_name.values())
        profiles.sort(key=lambda profile: profile.name.casefold())
        return self.save(profiles)
