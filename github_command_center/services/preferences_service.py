from __future__ import annotations

import json
from pathlib import Path


DEFAULTS = {
    "theme": "clam",
    "theme_mode": "light",
    "font_size": 9,
    "history_limit": 200,
    "confirm_destructive": True,
    "default_branch": "main",
    # Modern command center state
    "last_repo": "",
    "workspace_roots": [],
    "onboarding_complete": False,
    "onboarding_version": 1,
    "favorites": [],
    "recents": [],
    "agent_log_roots": [],
    "font_scale": 1.0,
    "high_contrast": False,
    "reduced_motion": False,
}


class PreferencesService:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or Path.home() / ".gccc-preferences.json")

    def load(self) -> dict:
        if not self.path.exists():
            return dict(DEFAULTS)
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                return dict(DEFAULTS)
            return {**DEFAULTS, **value}
        except (OSError, json.JSONDecodeError):
            return dict(DEFAULTS)

    def save(self, values: dict) -> dict:
        clean = {**DEFAULTS, **values}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(clean, indent=2), encoding="utf-8")
        temporary.replace(self.path)
        return clean

    def update(self, **changes) -> dict:
        """Merge a few keys into the stored preferences and persist them."""
        values = self.load()
        values.update(changes)
        return self.save(values)

    def remember_command(self, command_id: str, *, limit: int = 8) -> list[str]:
        values = self.load()
        recents = [item for item in values.get("recents", []) if item != command_id]
        recents.insert(0, command_id)
        values["recents"] = recents[:limit]
        self.save(values)
        return values["recents"]

    def toggle_favorite(self, command_id: str) -> list[str]:
        values = self.load()
        favorites = list(values.get("favorites", []))
        if command_id in favorites:
            favorites.remove(command_id)
        else:
            favorites.append(command_id)
        values["favorites"] = favorites
        self.save(values)
        return favorites
