from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .update_policy import assess_update


@dataclass(slots=True)
class ReleaseMetadata:
    version: str
    notes_url: str
    installer_url: str
    sha256: str
    signature_url: str = ""


class UpdateService:
    """Offline-verifiable update metadata and downloaded-artifact validation."""

    @staticmethod
    def load_metadata(path: str | Path) -> ReleaseMetadata:
        values = json.loads(Path(path).read_text(encoding="utf-8"))
        return ReleaseMetadata(
            str(values["version"]),
            str(values.get("notes_url", "")),
            str(values["installer_url"]),
            str(values["sha256"]).lower(),
            str(values.get("signature_url", "")),
        )

    @staticmethod
    def is_allowed(current: str, metadata: ReleaseMetadata):
        return assess_update(current, metadata.version)

    @staticmethod
    def sha256(path: str | Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def verify(path: str | Path, metadata: ReleaseMetadata) -> bool:
        return UpdateService.sha256(path) == metadata.sha256
