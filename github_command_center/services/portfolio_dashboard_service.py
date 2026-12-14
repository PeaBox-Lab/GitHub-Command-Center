"""Local-first portfolio snapshot for the unified shell.

The dashboard is deliberately built from local Git state. Forge information is
attached only after the user asks for it, and even then this service receives
already-fetched rows instead of running a network command itself. That keeps
startup fast, testable and consistent with the app's process boundary.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Sequence

from ..core.error_boundary import HANDLED_EXCEPTIONS, report_error
from ..providers.base import normalize_review_item
from .workspace_discovery import RepositoryInfo, discover_repositories, inspect_repo
from .workspace_profile_service import WorkspaceProfile, WorkspaceProfileService

SCHEMA_VERSION = 1


def _text(value: object, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _path_key(value: str | Path) -> str:
    return str(Path(value).expanduser().resolve())


def _as_dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


@dataclass(slots=True)
class SourceStatus:
    """Provenance for one part of a snapshot."""

    status: str = "pending"
    checked_at: str | None = None
    error: str = ""
    roots: list[str] = field(default_factory=list)
    path: str = ""
    providers: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: object) -> SourceStatus:
        value = _as_dict(value)
        return cls(
            status=_text(value.get("status"), "pending"),
            checked_at=_text(value.get("checked_at")) or None,
            error=_text(value.get("error")),
            roots=[str(item) for item in value.get("roots", []) if isinstance(item, (str, Path))],
            path=_text(value.get("path")),
            providers=[str(item) for item in value.get("providers", []) if isinstance(item, str)],
        )


@dataclass(slots=True)
class LocalSnapshot:
    """Git state that never needs a network connection."""

    branch: str = ""
    head: str = ""
    changed: int = 0
    clean: bool = True
    valid: bool = False
    upstream: str = ""
    ahead: int | None = None
    behind: int | None = None
    health: str = "Unavailable"
    error: str = ""
    checked_at: str | None = None

    @classmethod
    def from_dict(cls, value: object) -> LocalSnapshot:
        value = _as_dict(value)
        return cls(
            branch=_text(value.get("branch")),
            head=_text(value.get("head")),
            changed=int(value.get("changed") or 0),
            clean=bool(value.get("clean", True)),
            valid=bool(value.get("valid", False)),
            upstream=_text(value.get("upstream")),
            ahead=int(value["ahead"]) if value.get("ahead") is not None else None,
            behind=int(value["behind"]) if value.get("behind") is not None else None,
            health=_text(value.get("health"), "Unavailable"),
            error=_text(value.get("error")),
            checked_at=_text(value.get("checked_at")) or None,
        )

    @classmethod
    def from_repository(cls, info: RepositoryInfo, checked_at: str) -> LocalSnapshot:
        return cls(
            branch=info.branch,
            changed=info.changed,
            clean=info.changed == 0,
            valid=info.valid,
            upstream=info.upstream,
            ahead=info.ahead if info.valid and info.upstream else None,
            behind=info.behind if info.valid and info.upstream else None,
            health=info.health,
            error=info.error,
            checked_at=checked_at,
        )


@dataclass(slots=True)
class ForgeSnapshot:
    """Remote state attached on demand; null means not loaded, never zero."""

    provider: str = ""
    status: str = "not_requested"
    checked_at: str | None = None
    pull_requests: list[dict] = field(default_factory=list)
    review_requested: int | None = None
    ci_status: str = "unknown"
    ci_conclusion: str | None = None
    ci_title: str = ""
    ci_url: str = ""
    error: str = ""

    @classmethod
    def from_dict(cls, value: object) -> ForgeSnapshot:
        value = _as_dict(value)
        rows = value.get("pull_requests", [])
        return cls(
            provider=_text(value.get("provider")),
            status=_text(value.get("status"), "not_requested"),
            checked_at=_text(value.get("checked_at")) or None,
            pull_requests=[row for row in rows if isinstance(row, dict)],
            review_requested=(
                int(value["review_requested"]) if value.get("review_requested") is not None else None
            ),
            ci_status=_text(value.get("ci_status"), "unknown"),
            ci_conclusion=_text(value.get("ci_conclusion")) or None,
            ci_title=_text(value.get("ci_title")),
            ci_url=_text(value.get("ci_url")),
            error=_text(value.get("error")),
        )


@dataclass(slots=True)
class PortfolioItem:
    """One repository card in the portfolio dashboard."""

    key: str
    name: str
    path: str
    origin: list[str] = field(default_factory=list)
    profile_name: str = ""
    note: str = ""
    local: LocalSnapshot = field(default_factory=LocalSnapshot)
    forge: ForgeSnapshot = field(default_factory=ForgeSnapshot)

    @classmethod
    def from_dict(cls, value: object) -> PortfolioItem | None:
        value = _as_dict(value)
        key = _text(value.get("key"))
        if not key:
            return None
        return cls(
            key=key,
            name=_text(value.get("name"), Path(key).name),
            path=_text(value.get("path"), key),
            origin=[str(item) for item in value.get("origin", []) if isinstance(item, str)],
            profile_name=_text(value.get("profile_name")),
            note=_text(value.get("note")),
            local=LocalSnapshot.from_dict(value.get("local")),
            forge=ForgeSnapshot.from_dict(value.get("forge")),
        )


def summarize(items: Sequence[PortfolioItem]) -> dict[str, int | None]:
    """Build compact counts for the dashboard header."""

    health = Counter(item.local.health for item in items)
    reviews = [
        item.forge.review_requested
        for item in items
        if item.forge.review_requested is not None
    ]
    ci_states = [
        item.forge.ci_status
        for item in items
        if item.forge.ci_status != "unknown"
    ]
    return {
        "total": len(items),
        "ready": health.get("Ready", 0),
        "needs_attention": health.get("Needs attention", 0),
        "unavailable": health.get("Unavailable", 0),
        "dirty": sum(1 for item in items if item.local.changed > 0),
        "ahead": sum(1 for item in items if bool(item.local.ahead)),
        "behind": sum(1 for item in items if bool(item.local.behind)),
        "pull_requests_needing_review": sum(reviews) if reviews else None,
        "ci_failed": sum(1 for status in ci_states if status == "failed") if ci_states else None,
        "forge_incomplete": sum(
            1 for item in items if item.forge.status not in ("ok", "not_applicable")
        ),
    }


@dataclass(slots=True)
class PortfolioSnapshot:
    """Serializable dashboard state with explicit source provenance."""

    schema_version: int = SCHEMA_VERSION
    generated_at: str = ""
    local: SourceStatus = field(default_factory=SourceStatus)
    profiles: SourceStatus = field(default_factory=SourceStatus)
    forge: SourceStatus = field(default_factory=lambda: SourceStatus(status="not_requested"))
    items: list[PortfolioItem] = field(default_factory=list)
    summary: dict[str, int | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.summary:
            self.summary = summarize(self.items)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_dict(cls, value: object) -> PortfolioSnapshot:
        value = _as_dict(value)
        if value.get("schema_version") != SCHEMA_VERSION:
            return cls()
        raw_items = value.get("items", [])
        items = [
            item
            for raw in raw_items
            if isinstance(raw, dict) and (item := PortfolioItem.from_dict(raw)) is not None
        ]
        snapshot = cls(
            schema_version=SCHEMA_VERSION,
            generated_at=_text(value.get("generated_at")),
            local=SourceStatus.from_dict(value.get("local")),
            profiles=SourceStatus.from_dict(value.get("profiles")),
            forge=(
                SourceStatus.from_dict(value["forge"])
                if "forge" in value
                else SourceStatus(status="not_requested")
            ),
            items=items,
        )
        snapshot.summary = summarize(items)
        return snapshot


class PortfolioDashboardService:
    """Builds and caches portfolio snapshots without network calls on startup."""

    def __init__(
        self,
        cache_path: str | Path | None = None,
        profiles: WorkspaceProfileService | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.cache_path = Path(
            cache_path or Path.home() / ".gccc-portfolio.json"
        )
        self.profiles = profiles or WorkspaceProfileService()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.snapshot = self.load()

    def _now(self) -> str:
        return self.clock().isoformat(timespec="seconds")

    def load(self) -> PortfolioSnapshot:
        """Read the last good snapshot; missing or malformed caches are not fatal."""

        if not self.cache_path.exists():
            return PortfolioSnapshot(generated_at=self._now())
        try:
            return PortfolioSnapshot.from_dict(json.loads(self.cache_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return PortfolioSnapshot(generated_at=self._now())

    def save(self, snapshot: PortfolioSnapshot | None = None) -> None:
        snapshot = snapshot or self.snapshot
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.cache_path.with_suffix(self.cache_path.suffix + ".tmp")
        temporary.write_text(snapshot.to_json(), encoding="utf-8")
        temporary.replace(self.cache_path)

    def refresh_local(
        self,
        roots: Sequence[str | Path],
        *,
        persist: bool = True,
    ) -> PortfolioSnapshot:
        """Discover repos and saved profiles, inspecting only local Git state."""

        root_values = [str(root) for root in roots]
        local_error = ""
        try:
            discovered = discover_repositories(root_values)
        except HANDLED_EXCEPTIONS as exc:
            discovered = []
            local_error = report_error("workspace discovery", exc)
        return self._assemble(
            discovered, root_values, local_error=local_error, persist=persist
        )

    def adopt_discovered(
        self,
        repositories: Sequence[RepositoryInfo],
        roots: Sequence[str | Path] = (),
        *,
        persist: bool = True,
    ) -> PortfolioSnapshot:
        """Reuse repositories already inspected by the shell's background scan."""

        return self._assemble(
            list(repositories), [str(root) for root in roots], persist=persist
        )

    def _assemble(
        self,
        discovered: Sequence[RepositoryInfo],
        root_values: Sequence[str],
        *,
        local_error: str = "",
        persist: bool = True,
    ) -> PortfolioSnapshot:
        checked_at = self._now()
        previous = self.snapshot
        profile_error = ""
        try:
            profiles = list(self.profiles.load())
        except HANDLED_EXCEPTIONS as exc:
            profiles = []
            profile_error = report_error("workspace profiles", exc)

        profile_by_path: dict[str, WorkspaceProfile] = {}
        for profile in profiles:
            profile_by_path[_path_key(profile.repository)] = profile

        forge_by_key = {item.key: item.forge for item in previous.items}
        items: list[PortfolioItem] = []
        seen: set[str] = set()

        for info in discovered:
            key = _path_key(info.path)
            matched_profile: WorkspaceProfile | None = profile_by_path.get(key)
            origin = ["discovery"]
            if matched_profile:
                origin.append("profile")
            items.append(
                PortfolioItem(
                    key=key,
                    name=info.name,
                    path=key,
                    origin=origin,
                    profile_name=matched_profile.name if matched_profile else "",
                    note=matched_profile.note if matched_profile else "",
                    local=LocalSnapshot.from_repository(info, checked_at),
                    forge=forge_by_key.get(key, ForgeSnapshot()),
                )
            )
            seen.add(key)

        for key, profile in profile_by_path.items():
            if key in seen:
                continue
            info = inspect_repo(key)
            items.append(
                PortfolioItem(
                    key=key,
                    name=Path(key).name,
                    path=key,
                    origin=["profile"],
                    profile_name=profile.name,
                    note=profile.note,
                    local=LocalSnapshot.from_repository(info, checked_at),
                    forge=forge_by_key.get(key, ForgeSnapshot()),
                )
            )
            seen.add(key)

        self.snapshot = PortfolioSnapshot(
            generated_at=checked_at,
            local=SourceStatus(
                status="error" if local_error else "ok",
                checked_at=checked_at,
                error=local_error,
                roots=list(root_values),
            ),
            profiles=SourceStatus(
                status="error" if profile_error else "ok",
                checked_at=checked_at,
                error=profile_error,
                path=str(self.profiles.path),
            ),
            forge=previous.forge,
            items=sorted(items, key=lambda item: item.name.casefold()),
            summary=summarize(items),
        )
        if persist:
            self.save()
        return self.snapshot

    @staticmethod
    def build_forge_snapshot(
        *,
        provider: str,
        pull_requests: Sequence[Mapping[str, object]] = (),
        workflows: Sequence[Mapping[str, object]] = (),
        error: str = "",
        checked_at: str = "",
    ) -> ForgeSnapshot:
        """Normalize already-fetched provider rows into one dashboard shape."""

        rows = [row for row in pull_requests if isinstance(row, dict)]
        normalized = [normalize_review_item(row) for row in rows]
        review_values = [
            len(row[key])
            for row in rows
            for key in ("reviewRequests", "requested_reviewers")
            if isinstance(row.get(key), list)
        ]
        ci = PortfolioDashboardService._ci_summary(workflows)
        return ForgeSnapshot(
            provider=provider,
            status="error" if error else "ok",
            checked_at=checked_at,
            pull_requests=normalized,
            review_requested=sum(review_values) if review_values else None,
            ci_status=ci["status"] or "unknown",
            ci_conclusion=ci["conclusion"] or None,
            ci_title=ci["title"] or "",
            ci_url=ci["url"] or "",
            error=error,
        )

    @staticmethod
    def _ci_summary(rows: Sequence[Mapping[str, object]]) -> dict[str, str | None]:
        latest = next((row for row in rows if isinstance(row, dict)), None)
        if latest is None:
            return {"status": "unknown", "conclusion": None, "title": "", "url": ""}
        status = _text(latest.get("status")).lower()
        conclusion = _text(latest.get("conclusion")).lower()
        if conclusion == "failure":
            state = "failed"
        elif status in ("in_progress", "queued", "waiting", "requested"):
            state = "running"
        elif conclusion == "success":
            state = "passed"
        elif conclusion:
            state = conclusion
        elif status:
            state = status
        else:
            state = "unknown"
        return {
            "status": state,
            "conclusion": conclusion or None,
            "title": _text(latest.get("displayTitle") or latest.get("name")),
            "url": _text(latest.get("url")),
        }

    def attach_forge(
        self,
        repo_path: str | Path,
        *,
        provider: str,
        pull_requests: Sequence[Mapping[str, object]] = (),
        workflows: Sequence[Mapping[str, object]] = (),
        error: str = "",
        persist: bool = True,
    ) -> ForgeSnapshot:
        """Attach remote status to one repository after a user-initiated fetch."""

        key = _path_key(repo_path)
        item = next((candidate for candidate in self.snapshot.items if candidate.key == key), None)
        if item is None:
            raise LookupError(f"Repository is not in the portfolio: {key}")
        checked_at = self._now()
        item.forge = self.build_forge_snapshot(
            provider=provider,
            pull_requests=pull_requests,
            workflows=workflows,
            error=error,
            checked_at=checked_at,
        )
        providers = [
            entry
            for entry in self.snapshot.forge.providers
            if entry != provider
        ]
        providers.append(provider)
        self.snapshot.forge = SourceStatus(
            status="error" if error else "ok",
            checked_at=checked_at,
            error=error,
            providers=providers,
        )
        self.snapshot.summary = summarize(self.snapshot.items)
        if persist:
            self.save()
        return item.forge


__all__ = [
    "ForgeSnapshot",
    "LocalSnapshot",
    "PortfolioDashboardService",
    "PortfolioItem",
    "PortfolioSnapshot",
    "SourceStatus",
    "summarize",
]
