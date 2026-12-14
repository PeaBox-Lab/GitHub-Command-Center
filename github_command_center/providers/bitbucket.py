"""Bitbucket adapter for Cloud and Data Center.

It accepts either the cross-platform ``bkt`` CLI or a gh-style ``bb`` CLI.
Both JSON envelopes are mapped to the normalized review-row shape used by
every other forge adapter.
"""

from __future__ import annotations

import json
import shutil

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item

_AUTO = "auto"
_STATE = {
    "open": "open",
    "merged": "closed",
    "declined": "closed",
    "superseded": "closed",
}
_ARRAY_KEYS = ("pull_requests", "pullRequests", "values", "results")


class BitbucketForgeProvider(ForgeProvider):
    info = ProviderInfo(
        id="bitbucket",
        name="Bitbucket",
        kind="forge",
        capabilities=("pull_requests",),
        homepage="https://bitbucket.org",
        description="Pull requests from Bitbucket Cloud or Data Center through bkt/bb.",
    )

    def __init__(
        self,
        runner: Runner,
        *,
        cli: str = _AUTO,
        workspace: str = "",
        project: str = "",
        repository: str = "",
        host: str = "",
    ):
        self._runner = runner
        self.cli = cli.strip() or _AUTO
        self.workspace = workspace.strip()
        self.project = project.strip()
        self.repository_name = repository.strip()
        self.host = host.strip().removeprefix("https://").strip("/")

    def configure(
        self,
        *,
        cli: str | None = None,
        workspace: str | None = None,
        project: str | None = None,
        repository: str | None = None,
        host: str | None = None,
    ) -> None:
        """Apply non-secret Bitbucket context from the local config."""
        if cli is not None:
            self.cli = cli.strip() or _AUTO
        if workspace is not None:
            self.workspace = workspace.strip()
        if project is not None:
            self.project = project.strip()
        if repository is not None:
            self.repository_name = repository.strip()
        if host is not None:
            self.host = host.strip().removeprefix("https://").strip("/")

    def _executable(self) -> str:
        if self.cli != _AUTO:
            return self.cli
        return "bkt" if shutil.which("bkt") else "bb"

    def available(self) -> bool:
        return shutil.which(self._executable()) is not None

    def _command(self, limit: int) -> tuple[str, ...]:
        executable = self._executable()
        command = [executable, "pr", "list"]
        if executable == "bkt":
            command.extend(("--state", "OPEN", "--limit", str(limit), "--json"))
            if self.workspace:
                command.extend(("--workspace", self.workspace))
            if self.project:
                command.extend(("--project", self.project))
        else:
            command.extend(("--limit", str(limit), "--json"))
            if self.workspace:
                command.extend(("--workspace", self.workspace))
        if self.repository_name:
            command.extend(("--repo", self.repository_name))
        if self.host and executable == "bkt" and not self.project:
            command.extend(("--context", self.host))
        return tuple(command)

    def _rows(self, limit: int) -> list[dict]:
        try:
            value = json.loads(self._runner(self._command(limit)))
        except (ValueError, OSError):
            return []
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            for key in _ARRAY_KEYS:
                items = value.get(key)
                if isinstance(items, list):
                    return [item for item in items if isinstance(item, dict)]
        return []

    def pull_requests(self, limit: int = 25) -> list[dict]:
        normalized: list[dict] = []
        for row in self._rows(limit):
            author = row.get("author") or {}
            login = ""
            if isinstance(author, dict):
                login = (
                    author.get("nickname")
                    or author.get("display_name")
                    or author.get("displayName")
                    or author.get("login")
                    or ""
                )
            elif author:
                login = str(author)
            links = row.get("links") or {}
            html = links.get("html") if isinstance(links, dict) else {}
            url = row.get("url") or (html.get("href") if isinstance(html, dict) else "")
            item = normalize_review_item(
                {
                    "number": row.get("id", row.get("number", "")),
                    "title": row.get("title", ""),
                    "state": row.get("state", ""),
                    "author": {"login": login},
                    "url": url,
                }
            )
            item["state"] = _STATE.get(item["state"], item["state"])
            normalized.append(item)
        return normalized


__all__ = ["BitbucketForgeProvider"]
