"""GitHub adapter built on the GitHub CLI.

This is the first ``ForgeProvider``. Additional forges can be added as new
classes and registered in ``ProviderRegistry`` or advertised through the
``gccc.providers`` entry-point group.
"""

from __future__ import annotations

import json
import shutil

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item

_STATUS_JQ = (
    'to_entries | map(. as $entry | '
    '($entry.value | if type == "array" then .[] elif type == "object" then . else empty end) | '
    '{number: .number, title: .title, state: .state, author: .author, url: .url, category: $entry.key})'
)

_SEARCH_COMMANDS = {
    "issues": ("issues", "Issue", "number,title,state,author,url,repository"),
    "prs": ("prs", "Pull request", "number,title,state,author,url,repository"),
    "repos": ("repos", "Repository", "fullName,name,description,url,visibility,language,owner"),
}


def _search_repository(value) -> str:
    if isinstance(value, dict):
        return str(
            value.get("nameWithOwner")
            or value.get("fullName")
            or value.get("full_name")
            or value.get("name")
            or ""
        )
    return str(value or "")


def _normalize_search_row(row: dict, kind: str) -> dict:
    if kind == "Repository":
        owner = row.get("owner") or {}
        full_name = str(row.get("fullName") or row.get("name") or "")
        return {
            "kind": kind,
            "number": "",
            "title": full_name,
            "state": str(row.get("visibility") or row.get("language") or "").lower(),
            "repository": full_name,
            "author": {
                "login": owner.get("login", "") if isinstance(owner, dict) else str(owner)
            },
            "url": row.get("url", ""),
        }
    result = normalize_review_item(row)
    result["kind"] = kind
    result["repository"] = _search_repository(row.get("repository"))
    return result


class GitHubForgeProvider(ForgeProvider):
    info = ProviderInfo(
        id="github",
        name="GitHub",
        kind="forge",
        capabilities=(
            "pull_requests", "actions", "security", "releases", "issues", "my_work", "search",
        ),
        homepage="https://github.com",
        description="Pull requests, issues, my work, search, Actions and alerts through the GitHub CLI.",
    )

    def __init__(self, runner: Runner):
        self._runner = runner

    def available(self) -> bool:
        return shutil.which("gh") is not None

    def _rows(self, *args: str) -> list[dict]:
        try:
            value = json.loads(self._runner(("gh", *args)))
        except (ValueError, OSError):
            return []
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    def pull_requests(self, limit: int = 25) -> list[dict]:
        rows = self._rows(
            "pr", "list",
            "--json", "number,title,state,author,url",
            "--limit", str(limit),
        )
        return [normalize_review_item(row) for row in rows]

    def issues(self, limit: int = 25) -> list[dict]:
        rows = self._rows(
            "issue", "list",
            "--json", "number,title,state,author,url",
            "--limit", str(limit),
        )
        return [normalize_review_item(row) for row in rows]

    def my_work(self, limit: int = 25) -> list[dict]:
        """Flatten the issue and PR status inboxes into normalized rows."""
        rows: list[dict] = []
        for command, kind in (("issue", "Issue"), ("pr", "Pull request")):
            found = self._rows(
                command, "status",
                "--json", "number,title,state,author,url",
                "--jq", _STATUS_JQ,
            )
            for item in found:
                row = normalize_review_item(item)
                row["kind"] = kind
                row["category"] = str(item.get("category") or "").replace("_", " ")
                rows.append(row)
        return rows[:limit]

    def search(self, query: str, scope: str = "issues", limit: int = 25) -> list[dict]:
        """Search issues, pull requests or repositories with a user-supplied query."""
        query = str(query or "").strip()
        if not query or len(query) > 200:
            raise ValueError("Enter a search query of at most 200 characters")
        spec = _SEARCH_COMMANDS.get(scope)
        if spec is None:
            raise ValueError(f"Unsupported search scope: {scope}")
        command, kind, fields = spec
        rows = self._rows(
            "search", command,
            "--json", fields,
            "--limit", str(limit),
            "--", query,
        )
        return [_normalize_search_row(row, kind) for row in rows][:limit]

    def workflows(self, limit: int = 10) -> list[dict]:
        return self._rows(
            "run", "list",
            "--json", "databaseId,displayTitle,status,conclusion,url",
            "--limit", str(limit),
        )

    def security_alerts(self, limit: int = 25) -> list[dict]:
        """Return open Dependabot and code-scanning alerts for the current repo."""
        dependabot = self._rows(
            "api", "repos/{owner}/{repo}/dependabot/alerts",
            "--jq", (
                '.[] | select(.state == "open") | '
                '{number: .number, state: .state, '
                'severity: .security_advisory.severity, '
                'summary: .security_advisory.summary, '
                'package: .dependency.package.name, html_url: .html_url}'
            ),
        )
        code_scanning = self._rows(
            "api", "repos/{owner}/{repo}/code-scanning/alerts",
            "--jq", (
                '.[] | select(.state == "open") | '
                '{number: .number, state: .state, severity: .rule.severity, '
                'summary: .rule.name, html_url: .html_url}'
            ),
        )
        return [*dependabot, *code_scanning][:limit]


__all__ = ["GitHubForgeProvider"]
