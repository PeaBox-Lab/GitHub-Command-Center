"""Aggregate dependency and security alerts from any provider on demand.

The service is UI-free and never calls a provider during construction. Each
forge either exposes ``security_alerts(limit)`` or is reported as unsupported;
a failing forge does not hide alerts from the others.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS


@dataclass(slots=True)
class ForgeAlert:
    provider: str
    provider_name: str
    severity: str
    title: str
    state: str
    package: str
    url: str
    number: str = ""

    @classmethod
    def from_row(cls, row: object, provider_id: str, provider_name: str) -> ForgeAlert | None:
        if not isinstance(row, dict):
            return None
        package = row.get("package")
        if isinstance(package, dict):
            package_name = str(package.get("name") or package.get("ecosystem") or "")
        else:
            package_name = str(package or "")
        title = (
            row.get("summary")
            or row.get("title")
            or row.get("description")
            or row.get("rule")
            or package_name
            or "Security alert"
        )
        return cls(
            provider=provider_id,
            provider_name=provider_name,
            severity=str(
                row.get("severity") or row.get("level") or row.get("risk") or "unknown"
            ).lower(),
            title=str(title),
            state=str(row.get("state") or row.get("status") or "open").lower(),
            package=package_name,
            url=str(row.get("html_url") or row.get("url") or ""),
            number=str(row.get("number") or row.get("id") or ""),
        )


@dataclass(slots=True)
class ForgeAlertIssue:
    provider: str
    provider_name: str
    reason: str


@dataclass(slots=True)
class ForgeAlertReport:
    alerts: list[ForgeAlert] = field(default_factory=list)
    issues: list[ForgeAlertIssue] = field(default_factory=list)
    providers: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        if not self.providers:
            return "No forge exposes security alerts yet"
        return (
            f"{len(self.alerts)} alert(s) from {len(self.providers)} forge(s); "
            f"{len(self.issues)} provider issue(s)"
        )

    def to_json(self) -> str:
        import json

        return json.dumps(asdict(self), indent=2)


class ForgeAlertsService:
    """Call capable providers one by one and normalize any usable rows."""

    def collect(self, providers: Iterable[object], *, limit: int = 25) -> ForgeAlertReport:
        report = ForgeAlertReport()
        for provider in providers:
            info = getattr(provider, "info", None)
            provider_id = str(getattr(info, "id", "unknown"))
            provider_name = str(getattr(info, "name", provider_id))
            capabilities = tuple(getattr(info, "capabilities", ()))
            if "security" not in capabilities:
                report.issues.append(
                    ForgeAlertIssue(provider_id, provider_name, "Security alerts not supported")
                )
                continue
            method = getattr(provider, "security_alerts", None)
            if not callable(method):
                report.issues.append(
                    ForgeAlertIssue(
                        provider_id, provider_name, "Provider does not implement security_alerts"
                    )
                )
                continue
            try:
                rows = method(limit)
            except HANDLED_EXCEPTIONS as exc:
                report.issues.append(ForgeAlertIssue(provider_id, provider_name, str(exc)))
                continue
            try:
                usable_rows = list(rows)[:limit]
            except (TypeError, ValueError) as exc:
                report.issues.append(
                    ForgeAlertIssue(provider_id, provider_name, f"Invalid alert rows: {exc}")
                )
                continue
            alerts = [
                alert
                for row in usable_rows
                if (alert := ForgeAlert.from_row(row, provider_id, provider_name)) is not None
            ]
            report.alerts.extend(alerts)
            report.providers.append(provider_id)
        report.alerts.sort(
            key=lambda item: (
                item.severity.casefold(),
                item.provider.casefold(),
                item.title.casefold(),
            )
        )
        return report


__all__ = ["ForgeAlert", "ForgeAlertIssue", "ForgeAlertReport", "ForgeAlertsService"]
