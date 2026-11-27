"""GitHub Enterprise Server adapter built on ``gh api``.

``gh pr list`` cannot target an arbitrary host, but ``gh api`` accepts
``--hostname``. This adapter uses the GitHub REST calls with the current
repository placeholders and returns the same normalized rows as GitHub.com.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item

_BASE_INFO = ProviderInfo(
    id="github_enterprise",
    name="GitHub Enterprise",
    kind="forge",
    capabilities=("pull_requests", "issues", "actions"),
    homepage="https://github.com",
    description="Pull requests, issues and Actions from a self-hosted GitHub Enterprise Server.",
)


class GitHubEnterpriseForgeProvider(ForgeProvider):
    def __init__(self, runner: Runner, *, hostname: str = ""):
        self._runner = runner
        self.info = _BASE_INFO
        self.configure(hostname=hostname)

    def configure(self, *, hostname: str | None = None) -> None:
        """Apply the non-secret hostname; an empty hostname disables this adapter."""
        if hostname is None:
            return
        self.hostname = hostname.strip().removeprefix("https://").strip("/")
        self.info = (
            replace(_BASE_INFO, homepage=f"https://{self.hostname}")
            if self.hostname
            else _BASE_INFO
        )

    def available(self) -> bool:
        return bool(self.hostname) and shutil.which("gh") is not None

    def _rows(self, endpoint: str, jq: str) -> list[dict]:
        command = (
            "gh",
            "api",
            endpoint,
            "--hostname",
            self.hostname,
            "--jq",
            jq,
        )
        try:
            value = json.loads(self._runner(command))
        except (ValueError, OSError):
            return []
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    @staticmethod
    def _login(row: dict) -> str:
        user = row.get("user")
        if isinstance(user, dict):
            return str(row.get("login") or user.get("login") or "")
        return str(row.get("login") or user or "")

    @staticmethod
    def _row(number: str | int, title: str, state: str, login: str, url: str) -> dict:
        return normalize_review_item(
            {
                "number": number,
                "title": title,
                "state": state,
                "author": {"login": login},
                "url": url,
            }
        )

    def pull_requests(self, limit: int = 25) -> list[dict]:
        jq = (
            "[.[] | {number: .number, title: .title, state: .state, "
            f"login: .user.login, url: .html_url}}] | .[:{limit}]"
        )
        rows = self._rows(f"repos/{{owner}}/{{repo}}/pulls?state=open&per_page={limit}", jq)
        return [
            self._row(
                row.get("number", ""),
                row.get("title", ""),
                row.get("state", ""),
                self._login(row),
                row.get("url") or row.get("html_url", ""),
            )
            for row in rows
        ]

    def issues(self, limit: int = 25) -> list[dict]:
        jq = (
            "[.[] | select(has(\"pull_request\") | not) | "
            "{number: .number, title: .title, state: .state, "
            f"login: .user.login, url: .html_url}}] | .[:{limit}]"
        )
        rows = self._rows(f"repos/{{owner}}/{{repo}}/issues?state=open&per_page={limit}", jq)
        return [
            self._row(
                row.get("number", ""),
                row.get("title", ""),
                row.get("state", ""),
                row.get("login", ""),
                row.get("url", ""),
            )
            for row in rows
        ]

    def workflows(self, limit: int = 10) -> list[dict]:
        jq = (
            "[.workflow_runs[] | {displayTitle: .name, status: .status, "
            "conclusion: .conclusion, url: .html_url}]"
        )
        return self._rows(
            f"repos/{{owner}}/{{repo}}/actions/runs?per_page={limit}", jq
        )


__all__ = ["GitHubEnterpriseForgeProvider"]
