"""Named fleet runbooks with local storage and CI workflow export.

A recipe captures one reviewed fleet action so it can be reused without
retyping a command or pattern. Export produces a starting-point GitHub Actions
workflow that a human should review before committing it to a repository.
"""

from __future__ import annotations

import json
import shlex
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .fleet_operations_service import CHECKOUT, EXEC, GREP, OPERATIONS

_SIMPLE_COMMANDS = {
    "status": ("git", "status", "--short"),
    "fetch": ("git", "fetch", "--all", "--prune"),
    "pull": ("git", "pull", "--ff-only"),
    "push": ("git", "push"),
}


@dataclass(frozen=True)
class FleetRecipe:
    name: str
    operation: str
    argument: str = ""
    description: str = ""


class FleetRecipeService:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path or Path.home() / ".gccc-fleet-recipes.json")

    @staticmethod
    def validate(recipe: FleetRecipe) -> FleetRecipe:
        name = recipe.name.strip()
        if not name:
            raise ValueError("A recipe name is required")
        if recipe.operation not in OPERATIONS:
            raise ValueError(f"Unsupported recipe operation: {recipe.operation}")
        argument = recipe.argument.strip()
        if recipe.operation in (CHECKOUT, EXEC, GREP) and not argument:
            raise ValueError("This operation needs a branch, command or pattern")
        return FleetRecipe(name, recipe.operation, argument, recipe.description.strip())

    def load(self) -> list[FleetRecipe]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS:
            return []
        recipes: list[FleetRecipe] = []
        for item in data if isinstance(data, list) else []:
            if not isinstance(item, dict) or not item.get("name") or not item.get("operation"):
                continue
            try:
                recipes.append(
                    self.validate(
                        FleetRecipe(
                            str(item["name"]),
                            str(item["operation"]),
                            str(item.get("argument", "")),
                            str(item.get("description", "")),
                        )
                    )
                )
            except ValueError:
                continue
        return recipes

    def save(self, recipes: Iterable[FleetRecipe]) -> list[FleetRecipe]:
        clean = sorted(
            (self.validate(recipe) for recipe in recipes),
            key=lambda recipe: recipe.name.casefold(),
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps([asdict(recipe) for recipe in clean], indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)
        return clean

    def upsert(self, recipe: FleetRecipe) -> list[FleetRecipe]:
        clean = self.validate(recipe)
        recipes = [item for item in self.load() if item.name.casefold() != clean.name.casefold()]
        recipes.append(clean)
        return self.save(recipes)

    def remove(self, name: str) -> list[FleetRecipe]:
        recipes = [item for item in self.load() if item.name.casefold() != name.casefold()]
        return self.save(recipes)

    def export_to(self, target: str | Path) -> Path:
        destination = Path(target)
        destination.write_text(
            json.dumps([asdict(recipe) for recipe in self.load()], indent=2),
            encoding="utf-8",
        )
        return destination

    def import_from(self, source: str | Path) -> list[FleetRecipe]:
        try:
            data = json.loads(Path(source).read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS as exc:
            raise ValueError(f"Could not read recipes: {exc}") from exc
        if not isinstance(data, list):
            raise ValueError("Recipe files must contain a JSON list")
        recipes = [
            self.validate(
                FleetRecipe(
                    str(item["name"]),
                    str(item["operation"]),
                    str(item.get("argument", "")),
                    str(item.get("description", "")),
                )
            )
            for item in data
            if isinstance(item, dict) and "name" in item and "operation" in item
        ]
        return self.save(recipes)

    @staticmethod
    def command_for(recipe: FleetRecipe) -> tuple[str, ...]:
        clean = FleetRecipeService.validate(recipe)
        if clean.operation in _SIMPLE_COMMANDS:
            return _SIMPLE_COMMANDS[clean.operation]
        if clean.operation == CHECKOUT:
            return ("git", "checkout", "-b", clean.argument)
        if clean.operation == GREP:
            return ("git", "grep", "-n", "-I", "-e", clean.argument, "--")
        return tuple(shlex.split(clean.argument, posix=False))

    @classmethod
    def to_workflow_yaml(cls, recipe: FleetRecipe, *, workflow_name: str = "") -> str:
        command = " ".join(shlex.quote(part) for part in cls.command_for(recipe))
        name = workflow_name.strip() or f"GCC - {recipe.name.strip()}"
        description = recipe.description.strip() or recipe.name.strip()
        return "\n".join(
            (
                "# Generated by Git Command Center. Review before using in CI.",
                f"name: {json.dumps(name)}",
                "on:",
                "  workflow_dispatch:",
                "jobs:",
                "  fleet:",
                "    runs-on: ubuntu-latest",
                "    steps:",
                "      - uses: actions/checkout@v4",
                f"      - name: {json.dumps(description)}",
                f"        run: {json.dumps(command)}",
                "",
            )
        )


__all__ = ["FleetRecipe", "FleetRecipeService"]
