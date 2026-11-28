"""Named workspace groups with tags, nested roots and shareable files.

A group is a local definition of where work lives. Roots are discovery
starting points and can be nested; repositories are explicit working trees.
Exported files use paths relative to the target file when possible, so the
definition can be committed to the repository that owns it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS

SCHEMA_VERSION = 1


def _clean_list(values: Iterable[object]) -> tuple[str, ...]:
    seen: set[str] = set()
    clean: list[str] = []
    for value in values:
        text = str(value).strip()
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            clean.append(text)
    return tuple(clean)


@dataclass(frozen=True)
class WorkspaceGroup:
    name: str
    roots: tuple[str, ...] = ()
    repositories: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    note: str = ""

    @property
    def paths(self) -> tuple[str, ...]:
        """Every discovery path, de-duplicated with nested repos collapsed."""
        roots = _clean_list(self.roots)
        repositories = [
            repository
            for repository in _clean_list(self.repositories)
            if not any(self._under_root(repository, root) for root in roots)
        ]
        return _clean_list((*roots, *repositories))

    @staticmethod
    def _under_root(path: str, root: str) -> bool:
        candidate = Path(path).expanduser().resolve()
        parent = Path(root).expanduser().resolve()
        return candidate == parent or parent in candidate.parents

    @property
    def search_text(self) -> str:
        return " ".join(
            (self.name, self.note, *self.tags, *self.paths)
        ).casefold()


class WorkspaceGroupService:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path or Path.home() / ".gccc-workspace-groups.json")

    @staticmethod
    def validate(group: WorkspaceGroup) -> WorkspaceGroup:
        name = group.name.strip()
        if not name:
            raise ValueError("A workspace group name is required")
        return WorkspaceGroup(
            name=name,
            roots=_clean_list(group.roots),
            repositories=_clean_list(group.repositories),
            tags=_clean_list(group.tags),
            note=group.note.strip(),
        )

    @staticmethod
    def _objects(value: object) -> tuple[object, ...]:
        return tuple(value) if isinstance(value, (list, tuple)) else ()

    @staticmethod
    def _parse(value: object, base: Path | None = None) -> list[WorkspaceGroup]:
        raw_groups: list[object]
        if isinstance(value, dict):
            raw_groups = value.get("groups", []) if isinstance(value.get("groups"), list) else []
        elif isinstance(value, list):
            raw_groups = value
        else:
            return []

        groups: list[WorkspaceGroup] = []
        for item in raw_groups:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            try:
                groups.append(
                    WorkspaceGroupService.validate(
                        WorkspaceGroup(
                            name=str(item["name"]),
                            roots=tuple(
                                WorkspaceGroupService._absolute_path(path, base)
                                for path in WorkspaceGroupService._objects(item.get("roots"))
                            ),
                            repositories=tuple(
                                WorkspaceGroupService._absolute_path(path, base)
                                for path in WorkspaceGroupService._objects(
                                    item.get("repositories")
                                )
                            ),
                            tags=_clean_list(
                                WorkspaceGroupService._objects(item.get("tags"))
                            ),
                            note=str(item.get("note", "")),
                        )
                    )
                )
            except (ValueError, TypeError):
                continue
        return groups

    @staticmethod
    def _absolute_path(value: object, base: Path | None) -> str:
        path = Path(str(value)).expanduser()
        if path.is_absolute():
            return str(path.resolve())
        return str((base / path).resolve() if base else path)

    @staticmethod
    def _portable_path(value: str, base: Path | None) -> str:
        path = Path(value).expanduser().resolve()
        if base is None:
            return str(path)
        try:
            relative = path.relative_to(base.resolve())
        except ValueError:
            return str(path)
        return relative.as_posix()

    @staticmethod
    def _document(groups: Iterable[WorkspaceGroup], base: Path | None = None) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "groups": [
                {
                    **asdict(group),
                    "roots": tuple(
                        WorkspaceGroupService._portable_path(path, base)
                        for path in group.roots
                    ),
                    "repositories": tuple(
                        WorkspaceGroupService._portable_path(path, base)
                        for path in group.repositories
                    ),
                }
                for group in sorted(groups, key=lambda item: item.name.casefold())
            ],
        }

    def load(self) -> list[WorkspaceGroup]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS:
            return []
        return self._parse(data, self.path.parent)

    def save(self, groups: Iterable[WorkspaceGroup]) -> list[WorkspaceGroup]:
        clean = sorted(
            (self.validate(group) for group in groups),
            key=lambda group: group.name.casefold(),
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self._document(clean), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        temporary.replace(self.path)
        return clean

    def upsert(self, group: WorkspaceGroup) -> list[WorkspaceGroup]:
        clean = self.validate(group)
        groups = [item for item in self.load() if item.name.casefold() != clean.name.casefold()]
        groups.append(clean)
        return self.save(groups)

    def remove(self, name: str) -> list[WorkspaceGroup]:
        groups = [item for item in self.load() if item.name.casefold() != name.casefold()]
        return self.save(groups)

    def export_to(self, target: str | Path) -> Path:
        destination = Path(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self._document(self.load(), destination.parent), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return destination

    def import_from(self, source: str | Path) -> list[WorkspaceGroup]:
        """Merge a shareable file into local groups without deleting local work."""
        origin = Path(source)
        try:
            data = json.loads(origin.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS as exc:
            raise ValueError(f"Could not read workspace groups: {exc}") from exc
        imported = self._parse(data, origin.parent)
        if not imported:
            raise ValueError("No valid workspace groups found in that file")
        merged = {group.name.casefold(): group for group in self.load()}
        for group in imported:
            merged[group.name.casefold()] = group
        return self.save(merged.values())


__all__ = ["SCHEMA_VERSION", "WorkspaceGroup", "WorkspaceGroupService"]
