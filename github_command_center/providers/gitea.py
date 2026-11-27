"""Gitea, Forgejo and Codeberg adapter.

The modern Gitea CLI (``gt``) is preferred because it supports an explicit
``--host`` for self-managed instances. The older ``tea`` CLI is still accepted
when no host override is needed; use a named login in ``tea`` for custom hosts.
"""

from __future__ import annotations

import json
import shutil

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item

_AUTO = "auto"


class GiteaForgeProvider(ForgeProvider):
    info = ProviderInfo(
        id="gitea",
        name="Gitea / Forgejo",
        kind="forge",
        capabilities=("pull_requests", "issues"),
        homepage="https://gitea.com",
        description="Pull requests and issues from Gitea, Forgejo and Codeberg through their CLI.",
    )

    def __init__(self, runner: Runner, *, cli: str = _AUTO, host: str = ""):
        self._runner = runner
        self.cli = cli.strip() or _AUTO
        self.host = host.strip().removeprefix("https://").strip("/")

    def configure(self, *, cli: str | None = None, host: str | None = None) -> None:
        """Apply non-secret connection settings from the local config."""
        if cli is not None:
            self.cli = cli.strip() or _AUTO
        if host is not None:
            self.host = host.strip().removeprefix("https://").strip("/")

    def _executable(self) -> str:
        if self.cli != _AUTO:
            return self.cli
        return "gt" if shutil.which("gt") else "tea"

    def available(self) -> bool:
        return shutil.which(self._executable()) is not None

    def _command(self, *args: str) -> tuple[str, ...]:
        executable = self._executable()
        if self.host and executable == "gt":
            return (executable, "--host", self.host, *args)
        return (executable, *args)

    def _rows(self, *args: str) -> list[dict]:
        try:
            value = json.loads(self._runner(self._command(*args)))
        except (ValueError, OSError):
            return []
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    def _list(self, kind: str, limit: int) -> list[dict]:
        if self._executable() == "gt":
            noun = "pr" if kind == "pull_requests" else "issue"
            return self._rows(
                noun,
                "list",
                "--json",
                "number,title,state,author,url",
                "--limit",
                str(limit),
            )
        noun = "pulls" if kind == "pull_requests" else "issues"
        return self._rows(
            noun,
            "list",
            "--output",
            "json",
            "--fields",
            "index,title,state,author,url",
            "--limit",
            str(limit),
        )

    def pull_requests(self, limit: int = 25) -> list[dict]:
        number_key = "number" if self._executable() == "gt" else "index"
        return [
            normalize_review_item(row, number_key=number_key)
            for row in self._list("pull_requests", limit)
        ]

    def issues(self, limit: int = 25) -> list[dict]:
        number_key = "number" if self._executable() == "gt" else "index"
        return [
            normalize_review_item(row, number_key=number_key)
            for row in self._list("issues", limit)
        ]


__all__ = ["GiteaForgeProvider"]
