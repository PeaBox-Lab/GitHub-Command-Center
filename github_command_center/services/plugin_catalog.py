"""Offline plugin catalog built on the existing manifest security model.

This is the local foundation for a marketplace: discover reference and
user-supplied manifests, assess them against the trust policy, and copy a
reviewed manifest into a repository. It never downloads, executes, signs or
contacts a publisher. Installation is a dry-run first, local file operation.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator, Sequence

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .plugin_security import PluginManifest, PluginSecurityService
from .plugin_trust import PluginTrustStore
from .plugin_verification import PluginKeyRing, PluginVerification, PluginVerificationService

BUNDLED_PLUGINS: tuple[dict, ...] = (
    {
        "manifest_version": 1,
        "id": "com.githubcc.git-status",
        "name": "Local status glance",
        "version": "1.0.0",
        "publisher": "GitHub Command Center",
        "description": "Read-only working-tree summary for the selected repository.",
        "command": ["git", "status", "--short"],
        "permissions": ["process.execute", "git.read"],
    },
    {
        "manifest_version": 1,
        "id": "com.githubcc.pytest-quick",
        "name": "Local test suite",
        "version": "1.0.0",
        "publisher": "GitHub Command Center",
        "description": "Run the repository test suite with the local Python interpreter.",
        "command": ["python", "-m", "pytest", "-q"],
        "permissions": ["process.execute", "filesystem.read"],
    },
    {
        "manifest_version": 1,
        "id": "com.githubcc.forge-pr-list",
        "name": "Forge PR queue",
        "version": "1.0.0",
        "publisher": "GitHub Command Center",
        "description": "List open pull requests through the user's already-authenticated gh CLI.",
        "command": ["gh", "pr", "list"],
        "permissions": ["process.execute", "network.github"],
    },
)


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    plugin_id: str
    name: str
    version: str
    publisher: str
    description: str
    permissions: tuple[str, ...]
    command: tuple[str, ...]
    source: str
    path: str
    allowed: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    trusted: bool = False
    sha256: str = ""
    signature: str = ""
    verification: PluginVerification | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CatalogReport:
    entries: tuple[CatalogEntry, ...]
    summary: str
    policy: dict

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "policy": self.policy,
            "entries": [entry.to_dict() for entry in self.entries],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class PluginInstallPlan:
    plugin_id: str
    repository: str
    destination: str
    action: str
    reason: str
    allowed: bool
    errors: tuple[str, ...]
    payload: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PluginInstallResult:
    plugin_id: str
    destination: str
    action: str
    reason: str
    ok: bool

    def to_dict(self) -> dict:
        return asdict(self)


class PluginCatalogService:
    """Discover, assess and copy plugin manifests without running anything."""

    def __init__(
        self,
        *,
        catalog_path: str | Path | None = None,
        trust_path: str | Path | None = None,
        roots: Sequence[str | Path] = (),
        security: PluginSecurityService | None = None,
        keyring_path: str | Path | None = None,
        verification_key: str | Path | None = None,
        package: str | Path | None = None,
    ) -> None:
        self.catalog_path = Path(catalog_path or Path.home() / ".gccc-plugin-catalog.json").expanduser()
        self.trust = PluginTrustStore(trust_path)
        self.roots = [Path(root).expanduser() for root in roots]
        self.security = security or PluginSecurityService()
        self.verification = PluginVerificationService(PluginKeyRing(keyring_path))
        self.verification_requested = bool(verification_key or package)
        self.verification_key = b""
        if verification_key:
            try:
                self.verification_key = Path(verification_key).expanduser().read_bytes()
            except HANDLED_EXCEPTIONS as exc:
                raise ValueError(f"Could not read verification key: {exc}") from exc
        self.package = Path(package).expanduser() if package else None

    @staticmethod
    def _values(raw: object) -> tuple[dict, list[str]]:
        if not isinstance(raw, dict):
            return {}, ["Catalog entry must be a JSON object."]
        return dict(raw), []

    def _read_catalog_file(self, path: Path, source: str) -> Iterator[tuple[object, str, str, list[str]]]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS as exc:
            yield {}, source, str(path), [f"Catalog could not be read: {exc}"]
            return
        if isinstance(value, list):
            for item in value:
                yield item, source, str(path), []
            return
        if isinstance(value, dict):
            plugins = value.get("plugins", value)
            if isinstance(plugins, list):
                for item in plugins:
                    yield item, source, str(path), []
                return
        yield value, source, str(path), ["Catalog must contain a plugin object or a plugins array."]

    def _raw_entries(self) -> Iterator[tuple[object, str, str, list[str]]]:
        for raw in BUNDLED_PLUGINS:
            yield raw, "built-in", "built-in", []
        if self.catalog_path.is_file():
            yield from self._read_catalog_file(self.catalog_path, "user")
        for root in self.roots:
            folders = [root / ".git" / "gccc-plugins"]
            try:
                folders.extend(sorted(root.glob("*/.git/gccc-plugins")))
            except HANDLED_EXCEPTIONS:
                continue
            for folder in folders:
                if not folder.is_dir():
                    continue
                for path in sorted(folder.glob("*.json")):
                    yield from self._read_catalog_file(path, "project")

    def _entry(
        self,
        raw: object,
        source: str,
        path: str,
        extra_errors: Iterable[str],
        policy: dict,
    ) -> CatalogEntry:
        values, value_errors = self._values(raw)
        errors = [*value_errors, *extra_errors]
        warnings: list[str] = []
        try:
            manifest = PluginManifest.from_dict(values)
        except HANDLED_EXCEPTIONS as exc:
            manifest = PluginManifest(
                plugin_id=str(values.get("id", "invalid-entry")),
                name=str(values.get("name", "Invalid entry")),
                version="0.0.0",
                command=(),
            )
            errors.append(str(exc))
        assessment = self.security.assess(
            manifest,
            trusted_publishers=policy.get("publishers", ()),
            require_signature=bool(policy.get("require_signature", False)),
        )
        verification = None
        if self.verification_requested:
            verification = self.verification.verify(
                manifest,
                key=self.verification_key or None,
                package=self.package,
            )
            errors.extend(verification.errors)
            warnings.extend(verification.warnings)
        if policy.get("require_signature") and (verification is None or verification.state != "verified"):
            errors.append(
                "Signature verification is required by policy; pin the publisher key and verify with --key."
            )
        trusted = bool(manifest.publisher and manifest.publisher in set(policy.get("publishers", ())))
        return CatalogEntry(
            plugin_id=manifest.plugin_id,
            name=manifest.name,
            version=manifest.version,
            publisher=manifest.publisher,
            description=manifest.description,
            permissions=manifest.permissions,
            command=manifest.command,
            source=source,
            path=path,
            allowed=assessment.allowed and not errors,
            errors=tuple([*assessment.errors, *errors]),
            warnings=tuple([*assessment.warnings, *warnings]),
            trusted=trusted,
            sha256=manifest.sha256,
            signature=manifest.signature,
            verification=verification,
        )

    def list_entries(self, *, query: str = "", permission: str = "", allowed_only: bool = False) -> CatalogReport:
        policy = self.trust.load()
        entries = [self._entry(raw, source, path, errors, policy) for raw, source, path, errors in self._raw_entries()]
        if query.strip():
            needle = query.strip().casefold()
            entries = [
                entry
                for entry in entries
                if needle in " ".join(
                    [entry.plugin_id, entry.name, entry.publisher, entry.description, *entry.permissions, *entry.command]
                ).casefold()
            ]
        if permission.strip():
            entries = [entry for entry in entries if permission.strip() in entry.permissions]
        if allowed_only:
            entries = [entry for entry in entries if entry.allowed]
        entries.sort(key=lambda entry: (not entry.allowed, entry.source != "built-in", entry.name.casefold()))
        allowed = sum(1 for entry in entries if entry.allowed)
        trusted = sum(1 for entry in entries if entry.trusted)
        summary = f"{len(entries)} plugin(s) | {allowed} allowed | {len(entries) - allowed} blocked | {trusted} trusted publisher"
        return CatalogReport(entries=tuple(entries), summary=summary, policy=policy)

    def get(self, plugin_id: str) -> CatalogEntry | None:
        for entry in self.list_entries().entries:
            if entry.plugin_id == plugin_id:
                return entry
        return None

    def install_plan(
        self, entry: CatalogEntry, repository: str | Path, *, replace: bool = False
    ) -> PluginInstallPlan:
        repo = Path(repository).expanduser()
        destination = repo / ".git" / "gccc-plugins" / f"{entry.plugin_id}.json"
        errors = list(entry.errors)
        if not (repo / ".git").is_dir():
            errors.append("Target folder has no .git directory.")
        if not entry.allowed:
            errors.append("Plugin assessment blocks installation.")
        exists = destination.exists()
        action = "replace" if exists else "install"
        if exists and not replace:
            errors.append(
                "An installed manifest already exists; review it and rerun with --replace to overwrite."
            )
        allowed = not errors
        reason = (
            "Reviewed manifest would be copied into .git/gccc-plugins; no command is run."
            if allowed
            else "Blocked: " + "; ".join(errors)
        )
        payload = json.dumps(
            {
                "manifest_version": 1,
                "id": entry.plugin_id,
                "name": entry.name,
                "version": entry.version,
                "publisher": entry.publisher,
                "description": entry.description,
                "command": list(entry.command),
                "permissions": list(entry.permissions),
                "sha256": entry.sha256,
                "signature": entry.signature,
                "enabled": True,
            },
            indent=2,
            sort_keys=True,
            ensure_ascii=False,
        )
        return PluginInstallPlan(
            plugin_id=entry.plugin_id,
            repository=str(repo),
            destination=str(destination),
            action=action,
            reason=reason,
            allowed=allowed,
            errors=tuple(errors),
            payload=payload,
        )

    def install(self, plan: PluginInstallPlan) -> PluginInstallResult:
        if not plan.allowed:
            return PluginInstallResult(
                plugin_id=plan.plugin_id,
                destination=plan.destination,
                action="blocked",
                reason=plan.reason,
                ok=False,
            )
        destination = Path(plan.destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp = destination.with_suffix(destination.suffix + ".tmp")
        temp.write_text(plan.payload, encoding="utf-8")
        temp.replace(destination)
        return PluginInstallResult(
            plugin_id=plan.plugin_id,
            destination=str(destination),
            action=plan.action,
            reason="Installed reviewed local manifest",
            ok=True,
        )


__all__ = [
    "BUNDLED_PLUGINS",
    "CatalogEntry",
    "CatalogReport",
    "PluginCatalogService",
    "PluginInstallPlan",
    "PluginInstallResult",
]
