from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .git_service import GitService


@dataclass(slots=True)
class HealthSnapshot:
    branch: str
    head: str
    clean: bool
    changed: int
    upstream: str
    ahead: int | None
    behind: int | None
    object_status: str


class HealthSnapshotService:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        self.git = GitService(self.repo)

    def capture(self):
        state = self.git.repository_state()
        objects = self.git.execute("count-objects", "-vH", check=False).output
        return HealthSnapshot(
            state.branch,
            state.head,
            state.clean,
            len(state.changed_paths),
            state.upstream,
            state.ahead,
            state.behind,
            objects,
        )

    @staticmethod
    def to_json(snapshot):
        return json.dumps(asdict(snapshot), indent=2)
