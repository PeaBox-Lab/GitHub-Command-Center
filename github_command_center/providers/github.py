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


def _format_bytes(value) -> str:
    try:
        size = float(value)
    except (TypeError, ValueError):
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def _require_number(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Enter a numeric item number") from exc
    if number <= 0:
        raise ValueError("Enter a positive item number")
    return number


def _require_tag(value) -> str:
    tag = str(value or "").strip()
    if (
        not tag
        or len(tag) > 128
        or tag.startswith("-")
        or any(char.isspace() for char in tag)
    ):
        raise ValueError("Enter a release tag without spaces (at most 128 characters)")
    return tag


def _normalize_release_detail(row: dict) -> list[dict]:
    """Return one release summary row, its notes row and its asset rows."""
    tag = str(row.get("tagName") or "")
    if row.get("isDraft"):
        state = "draft"
    elif row.get("isPrerelease"):
        state = "prerelease"
    else:
        state = "published"
    summary = {
        "kind": "Release",
        "number": tag,
        "title": str(row.get("name") or tag),
        "state": state,
        "author": str(row.get("publishedAt") or row.get("createdAt") or ""),
        "url": str(row.get("url") or ""),
    }
    rows = [summary]
    body = " ".join(str(row.get("body") or "").split())[:480]
    if body:
        rows.append({
            "kind": "Notes", "number": "", "title": body,
            "state": "", "author": "", "url": "",
        })
    for asset in row.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        rows.append({
            "kind": "Asset",
            "number": asset.get("id") or asset.get("size", ""),
            "title": str(asset.get("name") or asset.get("label") or ""),
            "state": str(asset.get("contentType") or ""),
            "author": str(asset.get("downloadCount") or ""),
            "url": "",
        })
    return rows


def _normalize_issue_detail(row: dict) -> list[dict]:
    """Return one issue summary row followed by its comment rows."""
    labels = row.get("labels") or []
    label_names = ", ".join(
        str(label.get("name", "")) for label in labels
        if isinstance(label, dict) and label.get("name")
    )
    summary = normalize_review_item(row)
    summary["kind"] = "Issue"
    state = summary["state"]
    suffix = f"state: {state}"
    if label_names:
        suffix += f" · labels: {label_names}"
    summary["title"] = f"{summary['title']} · {suffix}"
    rows = [summary]
    for comment in row.get("comments") or []:
        if not isinstance(comment, dict):
            continue
        author = comment.get("author") or {}
        login = author.get("login", "") if isinstance(author, dict) else str(author)
        body = " ".join(str(comment.get("body") or "").split())[:240]
        rows.append({
            "kind": "Comment",
            "number": "",
            "title": body,
            "state": str(comment.get("createdAt") or ""),
            "author": {"login": login},
            "url": str(comment.get("url") or ""),
        })
    return rows


def _normalize_run_detail(row: dict) -> list[dict]:
    """Return one workflow-run summary row followed by its job rows."""
    summary = {
        "kind": "Actions run",
        "number": row.get("databaseId") or row.get("number", ""),
        "title": str(row.get("displayTitle") or row.get("name") or ""),
        "state": str(row.get("conclusion") or row.get("status") or "").lower(),
        "author": str(row.get("event") or ""),
        "url": str(row.get("url") or ""),
    }
    workflow = str(row.get("workflowName") or "")
    branch = str(row.get("headBranch") or "")
    if workflow:
        summary["title"] += f" · {workflow}"
    if branch:
        summary["title"] += f" · {branch}"
    rows = [summary]
    for job in row.get("jobs") or []:
        if not isinstance(job, dict):
            continue
        rows.append({
            "kind": "Job",
            "number": job.get("databaseId") or job.get("number", ""),
            "title": str(job.get("name") or job.get("displayTitle") or ""),
            "state": str(job.get("conclusion") or job.get("status") or "").lower(),
            "author": "",
            "url": str(job.get("url") or ""),
        })
    return rows


def _normalize_repo_list_row(row: dict) -> dict:
    language = row.get("primaryLanguage") or {}
    if isinstance(language, dict):
        language = language.get("name", "")
    return {
        "number": str(row.get("nameWithOwner") or row.get("name") or ""),
        "title": str(row.get("description") or row.get("nameWithOwner") or row.get("name") or ""),
        "state": str(row.get("visibility") or ("private" if row.get("isPrivate") else "public")).lower(),
        "author": str(language or ""),
        "url": str(row.get("url") or ""),
    }


def _normalize_repository(row: dict) -> dict:
    branch = row.get("defaultBranchRef") or {}
    return {
        "number": row.get("nameWithOwner", ""),
        "title": row.get("description") or row.get("nameWithOwner", ""),
        "state": str(row.get("visibility", "")).lower(),
        "author": branch.get("name", "") if isinstance(branch, dict) else str(branch),
        "url": row.get("url", ""),
    }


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
            "repository", "repo_list", "pr_detail", "pr_files", "issue_detail", "run_detail",
            "workflow_list", "cache_list", "release_detail",
        ),
        homepage="https://github.com",
        description=(
            "Repository summary and portfolio, pull requests with detail and changed files, "
            "issues with detail, my work, search, Actions runs with detail, workflow "
            "definitions, Actions caches, releases with detail and alerts through the GitHub CLI."
        ),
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

    def _object(self, *args: str) -> dict:
        try:
            value = json.loads(self._runner(("gh", *args)))
        except (ValueError, OSError):
            return {}
        return value if isinstance(value, dict) else {}

    def _lines(self, *args: str) -> list[str]:
        """Return non-empty lines from a read-only CLI command."""
        try:
            output = self._runner(("gh", *args))
        except (ValueError, OSError):
            return []
        return [line.strip() for line in output.splitlines() if line.strip()]

    def repository(self) -> list[dict]:
        """Return one normalized summary row for the current repository."""
        row = self._object(
            "repo", "view",
            "--json", "nameWithOwner,description,defaultBranchRef,url,visibility,stargazerCount",
        )
        return [_normalize_repository(row)] if row else []

    def repo_list(self, limit: int = 25) -> list[dict]:
        """Return normalized rows for the signed-in user's repositories."""
        rows = self._rows(
            "repo", "list",
            "--json", (
                "nameWithOwner,name,description,visibility,isPrivate,"
                "primaryLanguage,url"
            ),
            "--limit", str(limit),
            "--no-archived",
        )
        return [_normalize_repo_list_row(row) for row in rows][:limit]

    def pull_requests(self, limit: int = 25) -> list[dict]:
        rows = self._rows(
            "pr", "list",
            "--json", "number,title,state,author,url",
            "--limit", str(limit),
        )
        return [normalize_review_item(row) for row in rows]

    def pr_detail(self, number: int) -> list[dict]:
        """Return one PR summary row followed by its check rows."""
        number = _require_number(number)
        summary = self._object(
            "pr", "view", str(number),
            "--json", (
                "number,title,state,author,url,headRefName,baseRefName,"
                "mergeable,reviewDecision,reviews,comments"
            ),
        )
        if not summary:
            return []
        row = normalize_review_item(summary)
        row["kind"] = "Pull request"
        head = summary.get("headRefName", "")
        base = summary.get("baseRefName", "")
        mergeable = summary.get("mergeable", "")
        review = summary.get("reviewDecision", "")
        row["title"] = (
            f"{row['title']} · {head} → {base} · mergeable: {mergeable} · review: {review}"
        )
        checks = self._rows(
            "pr", "checks", str(number),
            "--json", "name,state,conclusion,link",
        )
        rows = [row]
        for check in checks:
            rows.append({
                "kind": "Check",
                "number": "",
                "title": check.get("name", ""),
                "state": str(check.get("conclusion") or check.get("state") or "").lower(),
                "author": "",
                "url": check.get("link", ""),
            })
        for review in (summary.get("reviews") or [])[:20]:
            if not isinstance(review, dict):
                continue
            author = review.get("author") or {}
            login = author.get("login", "") if isinstance(author, dict) else str(author)
            body = " ".join(str(review.get("body") or "").split())[:240]
            state = str(review.get("state") or "").lower()
            rows.append({
                "kind": "Review",
                "number": "",
                "title": body or state,
                "state": state,
                "author": {"login": login},
                "url": "",
            })
        for comment in (summary.get("comments") or [])[:20]:
            if not isinstance(comment, dict):
                continue
            author = comment.get("author") or {}
            login = author.get("login", "") if isinstance(author, dict) else str(author)
            body = " ".join(str(comment.get("body") or "").split())[:240]
            rows.append({
                "kind": "Comment",
                "number": "",
                "title": body,
                "state": str(comment.get("createdAt") or ""),
                "author": {"login": login},
                "url": str(comment.get("url") or ""),
            })
        return rows

    def pr_files(self, number: int) -> list[dict]:
        """Return one row per file changed by a pull request, without patch text."""
        number = _require_number(number)
        lines = self._lines(
            "pr", "diff", str(number),
            "--name-only",
            "--color", "never",
        )[:200]
        return [
            {
                "kind": "File",
                "number": index,
                "title": line[:300],
                "state": "",
                "author": "",
                "url": "",
            }
            for index, line in enumerate(lines, start=1)
        ]

    def issue_detail(self, number: int) -> list[dict]:
        """Return one issue summary row followed by its comment rows."""
        number = _require_number(number)
        row = self._object(
            "issue", "view", str(number),
            "--json", (
                "number,title,state,author,url,body,labels,comments,createdAt"
            ),
        )
        return _normalize_issue_detail(row) if row else []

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

    def actions(self, limit: int = 25) -> list[dict]:
        """Return normalized workflow-run rows for the current repository."""
        rows = self._rows(
            "run", "list",
            "--json", "databaseId,displayTitle,status,conclusion,event,url",
            "--limit", str(limit),
        )
        return [
            {
                "number": row.get("databaseId", ""),
                "title": row.get("displayTitle", ""),
                "state": str(row.get("conclusion") or row.get("status") or "").lower(),
                "author": row.get("event", ""),
                "url": row.get("url", ""),
            }
            for row in rows
        ]

    def run_detail(self, number: int) -> list[dict]:
        """Return one workflow-run summary row followed by its job rows."""
        number = _require_number(number)
        row = self._object(
            "run", "view", str(number),
            "--json", (
                "databaseId,number,displayTitle,name,status,conclusion,event,"
                "headBranch,workflowName,url,jobs"
            ),
        )
        return _normalize_run_detail(row) if row else []

    def workflow_list(self, limit: int = 25) -> list[dict]:
        """Return normalized workflow definitions for the current repository."""
        rows = self._rows(
            "workflow", "list",
            "--json", "id,name,path,state",
            "--limit", str(limit),
        )
        return [
            {
                "number": row.get("id", ""),
                "title": row.get("name", ""),
                "state": str(row.get("state") or "").lower(),
                "author": row.get("path", ""),
                "url": "",
            }
            for row in rows
        ][:limit]

    def cache_list(self, limit: int = 25) -> list[dict]:
        """Return normalized Actions cache rows for the current repository."""
        rows = self._rows(
            "cache", "list",
            "--json", "id,key,ref,sizeInBytes,createdAt,lastAccessedAt",
            "--limit", str(limit),
        )
        return [
            {
                "number": row.get("id", ""),
                "title": str(row.get("key") or "")[:200],
                "state": str(row.get("ref") or "")[:120],
                "author": _format_bytes(row.get("sizeInBytes")),
                "url": "",
            }
            for row in rows
        ][:limit]

    def releases(self, limit: int = 25) -> list[dict]:
        """Return normalized release rows; the list CLI does not return URLs."""
        rows = self._rows(
            "release", "list",
            "--json", "tagName,name,isLatest,isDraft,isPrerelease,publishedAt",
            "--limit", str(limit),
        )
        result = []
        for row in rows:
            if row.get("isLatest"):
                state = "latest"
            elif row.get("isDraft"):
                state = "draft"
            elif row.get("isPrerelease"):
                state = "prerelease"
            else:
                state = "published"
            tag = str(row.get("tagName") or "")
            result.append({
                "number": tag,
                "title": str(row.get("name") or tag),
                "state": state,
                "author": str(row.get("publishedAt") or ""),
                "url": "",
            })
        return result[:limit]

    def release_detail(self, tag: str) -> list[dict]:
        """Return one release summary row, its notes row and its asset rows."""
        tag = _require_tag(tag)
        row = self._object(
            "release", "view", tag,
            "--json", (
                "tagName,name,body,isDraft,isPrerelease,publishedAt,createdAt,url,assets"
            ),
        )
        return _normalize_release_detail(row) if row else []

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
