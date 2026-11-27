"""GitLab adapter built on the GitLab CLI (``glab``).

The same normalized rows as the GitHub adapter are returned, so the shell's
review queue does not need to know whether it is showing a PR or an MR. Pass
``hostname`` for a self-managed instance (for example ``gitlab.example.com``).
"""

from __future__ import annotations

import json
import shutil

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item


class GitLabForgeProvider(ForgeProvider):
    info = ProviderInfo(
        id="gitlab",
        name="GitLab",
        kind="forge",
        capabilities=("pull_requests", "issues", "releases"),
        homepage="https://gitlab.com",
        description="Merge requests and issues through the GitLab CLI, including self-managed hosts.",
    )

    def __init__(self, runner: Runner, hostname: str = ""):
        self._runner = runner
        self.hostname = hostname.strip().removeprefix("https://").strip("/")

    def available(self) -> bool:
        return shutil.which("glab") is not None

    def configure(self, *, hostname: str | None = None) -> None:
        """Apply the non-secret hostname for a self-managed instance."""
        if hostname is not None:
            self.hostname = hostname.strip().removeprefix("https://").strip("/")

    def _command(self, *args: str) -> tuple[str, ...]:
        if self.hostname:
            return ("glab", "--hostname", self.hostname, *args)
        return ("glab", *args)

    def _rows(self, *args: str) -> list[dict]:
        try:
            value = json.loads(self._runner(self._command(*args)))
        except (ValueError, OSError):
            return []
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    def pull_requests(self, limit: int = 25) -> list[dict]:
        rows = self._rows("mr", "list", "--output", "json", "--per-page", str(limit))
        return [normalize_review_item(row, number_key="iid", author_key="username", url_key="web_url") for row in rows]

    def issues(self, limit: int = 25) -> list[dict]:
        rows = self._rows("issue", "list", "--output", "json", "--per-page", str(limit))
        return [normalize_review_item(row, number_key="iid", author_key="username", url_key="web_url") for row in rows]


__all__ = ["GitLabForgeProvider"]
