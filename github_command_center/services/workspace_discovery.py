"""Local repository discovery for the command center workspace.

Pure-Python on purpose: discoverable from tests on headless machines, and
called from a background thread in the GUI so a large workspace never blocks
the UI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .git_service import GitCommandError, GitService

SKIP_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".tox",
        ".idea",
        ".vscode",
        "dist",
        "build",
        "site-packages",
    }
)


@dataclass(slots=True)
class RepositoryInfo:
    path: Path
    name: str
    branch: str = ""
    changed: int = 0
    upstream: str = ""
    ahead: int = 0
    behind: int = 0
    valid: bool = True
    error: str = ""

    @property
    def health(self) -> str:
        if not self.valid:
            return "Unavailable"
        if self.changed and self.ahead:
            return "Needs attention"
        if self.changed:
            return "Uncommitted work"
        if self.ahead:
            return "Ahead of remote"
        if self.behind:
            return "Behind remote"
        return "Ready"

    @property
    def summary(self) -> str:
        parts = [self.branch or "detached"]
        if self.changed:
            parts.append(f"{self.changed} change{'s' if self.changed != 1 else ''}")
        if self.ahead or self.behind:
            parts.append(f"+{self.ahead}/-{self.behind}")
        return "  ·  ".join(parts)


def find_git_repos(
    roots: os.PathLike[str] | str | list[str],
    *,
    max_depth: int = 4,
    max_repos: int = 250,
) -> list[Path]:
    """Return Git working trees found below *roots*, without following symlinks."""
    if isinstance(roots, (str, os.PathLike)):
        roots = [str(roots)]
    found: list[Path] = []
    seen: set[Path] = set()
    for raw in roots:
        root = Path(raw).expanduser()
        if not root.exists():
            continue
        if root.is_dir() and (root / ".git").exists():
            resolved = root.resolve()
            if resolved not in seen:
                seen.add(resolved)
                found.append(resolved)
            continue
        base_depth = len(root.resolve().parts)
        for dirpath, dirnames, _ in os.walk(root, followlinks=False):
            dirnames[:] = sorted(
                name
                for name in dirnames
                if name not in SKIP_DIRS and not name.startswith(".gccc-")
            )
            current = Path(dirpath)
            depth = len(current.parts) - base_depth
            if depth >= max_depth:
                dirnames.clear()
            if (current / ".git").exists():
                resolved = current.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
                    dirnames.clear()
                    if len(found) >= max_repos:
                        return found
    return found


def inspect_repo(path: Path | str) -> RepositoryInfo:
    """Inspect one working tree. Failures become a RepositoryInfo, never an exception."""
    root = Path(path).expanduser().resolve()
    info = RepositoryInfo(path=root, name=root.name)
    service = GitService(root)
    try:
        info.branch = service.text("branch", "--show-current").strip()
        status = service.execute("status", "--porcelain=v1", check=False)
        info.changed = len([line for line in status.stdout.splitlines() if line.strip()])
        upstream = service.execute(
            "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False
        )
        if upstream.ok:
            info.upstream = upstream.stdout.strip()
            info.ahead = int(service.text("rev-list", "--count", "@{u}..HEAD").strip() or 0)
            info.behind = int(service.text("rev-list", "--count", "HEAD..@{u}").strip() or 0)
    except (GitCommandError, FileNotFoundError, OSError, ValueError) as exc:
        info.valid = False
        info.error = str(exc)
    return info


def discover_repositories(
    roots: os.PathLike[str] | str | list[str],
    *,
    max_depth: int = 4,
    max_repos: int = 250,
) -> list[RepositoryInfo]:
    return [
        inspect_repo(path)
        for path in find_git_repos(roots, max_depth=max_depth, max_repos=max_repos)
    ]
