"""Local, non-secret settings for forge connections.

Credentials stay with the CLI that owns them (``gh auth``, ``glab auth``,
``gt login``, ``az login``). This service stores only the host, organization,
project and repository names GCC needs to address the right forge. It rejects
token-like keys so a future UI mistake cannot persist a secret in plain text.
"""

from __future__ import annotations

import json
from pathlib import Path

CONNECTION_FIELDS: dict[str, tuple[str, ...]] = {
    "gitlab": ("hostname",),
    "github_enterprise": ("hostname",),
    "gitea": ("cli", "host"),
    "azure_devops": ("organization", "project", "repository"),
    "bitbucket": ("cli", "workspace", "project", "repository", "host"),
}

SECRET_MARKERS = ("token", "password", "secret", "credential", "apikey", "api_key")


class ProviderConnectionsService:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or Path.home() / ".gccc-providers.json")

    def load(self) -> dict[str, dict[str, str]]:
        if not self.path.exists():
            return {}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(value, dict):
            return {}
        result: dict[str, dict[str, str]] = {}
        for provider_id, settings in value.items():
            if not isinstance(provider_id, str) or not isinstance(settings, dict):
                continue
            allowed = CONNECTION_FIELDS.get(provider_id, ())
            clean = {
                str(key): str(item).strip()
                for key, item in settings.items()
                if key in allowed and isinstance(item, (str, int, float))
            }
            if clean:
                result[provider_id] = clean
        return result

    def save(self, values: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
        clean = self._clean(values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(clean, indent=2), encoding="utf-8")
        temporary.replace(self.path)
        return clean

    def settings(self, provider_id: str) -> dict[str, str]:
        return dict(self.load().get(provider_id, {}))

    def update(self, provider_id: str, **changes) -> dict[str, dict[str, str]]:
        values = self.load()
        current = dict(values.get(provider_id, {}))
        current.update(self._validate(provider_id, changes))
        if current:
            values[provider_id] = current
        else:
            values.pop(provider_id, None)
        return self.save(values)

    def clear(self, provider_id: str) -> dict[str, dict[str, str]]:
        values = self.load()
        values.pop(provider_id, None)
        return self.save(values)

    def apply(self, registry) -> dict[str, dict[str, str]]:
        """Push saved settings into an existing provider registry."""
        values = self.load()
        for provider_id, settings in values.items():
            registry.configure_forge(provider_id, **settings)
        return values

    def _clean(self, values: dict) -> dict[str, dict[str, str]]:
        result: dict[str, dict[str, str]] = {}
        for provider_id, settings in values.items():
            if provider_id in CONNECTION_FIELDS and isinstance(settings, dict):
                clean = self._validate(provider_id, settings)
                if clean:
                    result[provider_id] = clean
        return result

    @staticmethod
    def _validate(provider_id: str, settings: dict) -> dict[str, str]:
        allowed = CONNECTION_FIELDS.get(provider_id)
        if allowed is None:
            raise ValueError(f"Unknown forge provider: {provider_id}")
        result: dict[str, str] = {}
        for key, value in settings.items():
            text = str(key).strip().lower()
            if any(marker in text for marker in SECRET_MARKERS):
                raise ValueError(f"Refusing to store secret field '{key}'")
            if text not in allowed:
                raise ValueError(f"Unsupported setting '{key}' for {provider_id}")
            if value is None:
                result[text] = ""
            elif isinstance(value, (str, int, float)):
                result[text] = str(value).strip()[:500]
            else:
                raise ValueError(f"Invalid value for '{key}'")
        return result


__all__ = ["CONNECTION_FIELDS", "ProviderConnectionsService"]
