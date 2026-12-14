"""Azure Repos adapter built on the Azure CLI.

Authentication and PATs stay in ``az``'s own credential store. GCC stores only
the non-secret organization, project and repository names needed to choose the
right context.
"""

from __future__ import annotations

import json
import shutil

from .base import ForgeProvider, ProviderInfo, Runner, normalize_review_item

_STATE = {
    "active": "open",
    "completed": "closed",
    "abandoned": "closed",
}


class AzureDevOpsForgeProvider(ForgeProvider):
    info = ProviderInfo(
        id="azure_devops",
        name="Azure DevOps",
        kind="forge",
        capabilities=("pull_requests",),
        homepage="https://dev.azure.com",
        description="Azure Repos pull requests through the Azure CLI.",
    )

    def __init__(
        self,
        runner: Runner,
        *,
        organization: str = "",
        project: str = "",
        repository: str = "",
    ):
        self._runner = runner
        self.organization = organization.strip()
        self.project = project.strip()
        self.repository_name = repository.strip()

    def configure(
        self,
        *,
        organization: str | None = None,
        project: str | None = None,
        repository: str | None = None,
    ) -> None:
        """Apply non-secret Azure DevOps context from the local config."""
        if organization is not None:
            self.organization = organization.strip()
        if project is not None:
            self.project = project.strip()
        if repository is not None:
            self.repository_name = repository.strip()

    def available(self) -> bool:
        return shutil.which("az") is not None

    def _command(self, *args: str) -> tuple[str, ...]:
        command = ["az", "repos", "pr", "list", *args]
        if self.organization:
            command.extend(("--organization", self.organization))
        if self.project:
            command.extend(("--project", self.project))
        if self.repository_name:
            command.extend(("--repository", self.repository_name))
        command.extend(("--output", "json"))
        return tuple(command)

    def _rows(self, *args: str) -> list[dict]:
        try:
            value = json.loads(self._runner(self._command(*args)))
        except (ValueError, OSError):
            return []
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    def pull_requests(self, limit: int = 25) -> list[dict]:
        rows = self._rows("--status", "active", "--top", str(limit))
        normalized: list[dict] = []
        for row in rows:
            author = row.get("createdBy") or {}
            login = (
                (author.get("uniqueName") or author.get("displayName"))
                if isinstance(author, dict)
                else author
            ) or row.get("author") or ""
            item = normalize_review_item(
                {
                    "number": row.get("pullRequestId", ""),
                    "title": row.get("title", ""),
                    "state": row.get("status", ""),
                    "author": {"login": login},
                    "url": row.get("url", ""),
                }
            )
            item["state"] = _STATE.get(item["state"], item["state"])
            normalized.append(item)
        return normalized


__all__ = ["AzureDevOpsForgeProvider"]
