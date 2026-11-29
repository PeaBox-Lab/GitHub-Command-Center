"""Offline publisher verification for plugin manifests.

GCC never stores key material. A publisher is pinned by the SHA-256 fingerprint
of a verification key the user already owns; the key is supplied explicitly for
one verification call and discarded. Signatures are checked with the existing
HMAC helper and declared SHA-256 digests are checked against a local package
file. Nothing is downloaded, executed or implicitly trusted.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .plugin_security import PluginManifest, PluginSecurityService

_FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class PluginVerification:
    """Result of one offline verification attempt."""

    publisher: str
    state: str  # verified | unverified | invalid
    summary: str
    fingerprint: str = ""
    signature_valid: bool | None = None
    package_valid: bool | None = None
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


class PluginKeyRing:
    """Non-secret store of publisher key fingerprints only.

    The key itself is never written to disk by GCC. Only its SHA-256 digest is
    kept, so a supplied key can be checked against the publisher the user
    explicitly pinned earlier.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path or Path.home() / ".gccc-plugin-keys.json").expanduser()

    @staticmethod
    def fingerprint(key: bytes) -> str:
        if not key:
            raise ValueError("A verification key is required")
        return hashlib.sha256(key).hexdigest()

    def load(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except HANDLED_EXCEPTIONS:
            return {}
        raw = value.get("keys", value) if isinstance(value, dict) else {}
        if not isinstance(raw, dict):
            return {}
        return {
            name.strip(): digest.lower()
            for name, digest in raw.items()
            if isinstance(name, str) and name.strip() and isinstance(digest, str) and _FINGERPRINT.fullmatch(digest.lower())
        }

    def save(self, keys: Mapping[str, str]) -> dict[str, str]:
        clean = {
            name.strip(): digest.lower()
            for name, digest in keys.items()
            if isinstance(name, str) and name.strip() and isinstance(digest, str) and _FINGERPRINT.fullmatch(digest.lower())
        }
        ordered = dict(sorted(clean.items(), key=lambda item: item[0].casefold()))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps({"version": 1, "keys": ordered}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)
        return ordered

    def set(self, publisher: str, key: bytes) -> str:
        name = publisher.strip()
        if not name:
            raise ValueError("A publisher name is required")
        digest = self.fingerprint(key)
        keys = self.load()
        keys[name] = digest
        self.save(keys)
        return digest

    def remove(self, publisher: str) -> dict[str, str]:
        name = publisher.strip()
        keys = self.load()
        keys.pop(name, None)
        return self.save(keys)


class PluginVerificationService:
    """Verify signatures and digests using only local, user-supplied inputs."""

    def __init__(self, keyring: PluginKeyRing | None = None) -> None:
        self.keyring = keyring or PluginKeyRing()

    def verify(
        self,
        manifest: PluginManifest,
        *,
        key: bytes | None = None,
        package: str | Path | None = None,
    ) -> PluginVerification:
        errors: list[str] = []
        warnings: list[str] = []
        details: list[str] = []
        signature_valid: bool | None = None
        package_valid: bool | None = None

        fingerprint = self.keyring.load().get(manifest.publisher, "")
        if not manifest.publisher:
            warnings.append("Publisher is not declared; a signature cannot be bound to a publisher.")
        elif not fingerprint:
            warnings.append(
                f"No verification key is pinned for publisher '{manifest.publisher}'; "
                "any signature would be unverified."
            )
        elif key is None:
            errors.append(
                f"A verification key pinned for publisher '{manifest.publisher}' is required; "
                "supply the key file explicitly."
            )
        elif not hmac.compare_digest(self.keyring.fingerprint(key), fingerprint):
            errors.append(
                f"The supplied key does not match the pinned fingerprint for publisher '{manifest.publisher}'."
            )
        elif not manifest.signature:
            errors.append(f"Manifest is unsigned; publisher '{manifest.publisher}' has a pinned verification key.")
        else:
            signature_valid = PluginSecurityService.verify_hmac(manifest, key)
            if signature_valid:
                details.append(f"Signature verified for '{manifest.publisher}'")
            else:
                errors.append("Manifest signature is invalid for the pinned publisher key.")

        if package is not None:
            path = Path(package).expanduser()
            if not path.is_file():
                errors.append(f"Package file does not exist: {path}")
            elif not manifest.sha256:
                warnings.append("Manifest declares no SHA-256; package integrity was not verified.")
            else:
                package_valid = PluginSecurityService.verify_file(path, manifest.sha256)
                if package_valid:
                    details.append("Package SHA-256 verified")
                else:
                    errors.append("Package SHA-256 does not match the declared digest.")
        else:
            warnings.append("No package file was supplied; SHA-256 integrity was not checked.")

        state = "invalid" if errors else ("verified" if signature_valid is True else "unverified")
        summary = " ".join(details) if details else (
            "Verification could not be completed." if errors else "No publisher key is pinned; signature is unverified."
        )
        return PluginVerification(
            publisher=manifest.publisher,
            state=state,
            summary=summary,
            fingerprint=fingerprint,
            signature_valid=signature_valid,
            package_valid=package_valid,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )


__all__ = ["PluginKeyRing", "PluginVerification", "PluginVerificationService"]
