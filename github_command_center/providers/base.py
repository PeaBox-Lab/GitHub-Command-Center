"""Stable contracts for forge, tool and app extensions.

Providers are intentionally small and free of tkinter so the same adapter can
serve the desktop shell, a future CLI/TUI and an agent/MCP surface. A *runner*
is injected instead of calling subprocess directly, which keeps providers
testable and preserves the application's single process boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

Runner = Callable[[tuple[str, ...]], str]


def normalize_review_item(
    row: dict,
    *,
    number_key: str = "number",
    author_key: str = "login",
    url_key: str = "url",
) -> dict:
    """Map any forge's PR/MR JSON into one shape the UI can render.

    GitHub returns ``author.login``; GitLab returns ``author.username``.
    Both are represented as ``author.login`` here so views stay forge-agnostic.
    """
    author = row.get("author") or {}
    if isinstance(author, dict):
        login = author.get(author_key) or author.get("username") or author.get("login") or ""
    else:
        login = str(author)
    state = str(row.get("state", "")).lower()
    state = {"opened": "open", "locked": "closed"}.get(state, state)
    return {
        "number": row.get(number_key, ""),
        "title": row.get("title", ""),
        "state": state,
        "author": {"login": login},
        "url": row.get(url_key, ""),
    }


@dataclass(frozen=True, slots=True)
class ProviderInfo:
    id: str
    name: str
    kind: str  # "forge" | "tool" | "app"
    capabilities: tuple[str, ...] = ()
    homepage: str = ""
    description: str = ""


class ForgeProvider(Protocol):
    """A hosting service (GitHub, GitLab, Gitea, ...)."""

    info: ProviderInfo

    def available(self) -> bool:
        """Whether credentials/CLI for this forge are usable right now."""

    def pull_requests(self, limit: int = 25) -> list[dict]:
        """Return normalized pull-request rows."""

    def my_work(self, limit: int = 25) -> list[dict]:
        """Return normalized rows from the forge's personal work inbox."""
        return []

    def search(self, query: str, scope: str = "issues", limit: int = 25) -> list[dict]:
        """Return normalized rows matching a user-supplied search query."""
        return []

    def repository(self) -> list[dict]:
        """Return a normalized summary row for the current repository."""
        return []

    def repo_list(self, limit: int = 25) -> list[dict]:
        """Return normalized rows for the signed-in user's repositories."""
        return []

    def actions(self, limit: int = 25) -> list[dict]:
        """Return normalized workflow-run rows."""
        return []

    def releases(self, limit: int = 25) -> list[dict]:
        """Return normalized release rows."""
        return []

    def pr_detail(self, number: int) -> list[dict]:
        """Return a PR summary row followed by its check rows."""
        return []

    def pr_files(self, number: int) -> list[dict]:
        """Return normalized file rows changed by a pull request."""
        return []

    def issue_detail(self, number: int) -> list[dict]:
        """Return an issue summary row followed by its comment rows."""
        return []

    def run_detail(self, number: int) -> list[dict]:
        """Return a workflow-run summary row followed by its job rows."""
        return []

    def workflow_list(self, limit: int = 25) -> list[dict]:
        """Return normalized workflow definition rows."""
        return []

    def cache_list(self, limit: int = 25) -> list[dict]:
        """Return normalized Actions cache rows."""
        return []

    def release_detail(self, tag: str) -> list[dict]:
        """Return a release summary row, its notes row and its asset rows."""
        return []


class ToolProvider(Protocol):
    """A developer tool that contributes commands to the palette."""

    info: ProviderInfo

    def commands(self) -> tuple[dict, ...]:
        """Return command descriptions: id, label, category, keywords."""


class AppLauncher(Protocol):
    """An online app or local executable that can be opened by name."""

    info: ProviderInfo

    def open(self, target: str) -> None:
        """Open *target* using the OS or a browser."""
