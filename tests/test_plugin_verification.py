"""Offline publisher verification: pinned fingerprints, HMAC checks, no downloads."""

from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import replace
from pathlib import Path

from github_command_center import cli
from github_command_center.services.plugin_catalog import PluginCatalogService
from github_command_center.services.plugin_security import PluginManifest, PluginSecurityService
from github_command_center.services.plugin_trust import PluginTrustStore
from github_command_center.services.plugin_verification import PluginKeyRing, PluginVerificationService

ROOT = Path(__file__).parents[1]
KEY = b"local-publisher-key-not-stored-by-gcc"


def _manifest(tmp_path: Path, *, publisher: str = "Example Labs", tampered: bool = False) -> PluginManifest:
    package = tmp_path / "plugin.py"
    package.write_text("print('local plugin')\n", encoding="utf-8")
    manifest = PluginManifest(
        plugin_id="com.example.signed",
        name="Signed local helper",
        version="1.2.3",
        command=("python", "-m", "pytest", "-q"),
        permissions=("process.execute", "filesystem.read"),
        publisher=publisher,
        description="A signed local helper",
        sha256=PluginSecurityService.digest(package),
    )
    signature = PluginSecurityService.sign_hmac(manifest, KEY)
    if tampered:
        signature = "0" * 64
    return replace(manifest, signature=signature)


def _run(capsys, argv: list[str]) -> tuple[int, str, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_keyring_stores_only_non_secret_fingerprints(tmp_path):
    path = tmp_path / "keys.json"
    ring = PluginKeyRing(path)

    assert ring.load() == {}
    fingerprint = ring.set("Example Labs", KEY)
    assert fingerprint == hashlib.sha256(KEY).hexdigest()

    saved = path.read_text(encoding="utf-8")
    assert fingerprint in saved
    assert "Example Labs" in saved
    assert "local-publisher-key" not in saved
    assert KEY.hex() not in saved
    assert ring.load() == {"Example Labs": fingerprint}

    assert ring.set("Other", b"another-key") != fingerprint
    assert set(ring.load()) == {"Example Labs", "Other"}
    assert ring.remove("Other") == {"Example Labs": fingerprint}


def test_keyring_rejects_invalid_keys_and_fingerprints(tmp_path):
    ring = PluginKeyRing(tmp_path / "keys.json")
    try:
        ring.fingerprint(b"")
    except ValueError as exc:
        assert "key is required" in str(exc)
    else:
        raise AssertionError("an empty key must be rejected")

    path = tmp_path / "keys.json"
    path.write_text(json.dumps({"keys": {"Example Labs": "not-a-fingerprint"}}), encoding="utf-8")
    assert ring.load() == {}
    try:
        ring.set("", KEY)
    except ValueError as exc:
        assert "publisher name" in str(exc)
    else:
        raise AssertionError("an empty publisher must be rejected")


def test_verification_checks_signature_and_package_without_network(tmp_path):
    path = tmp_path / "keys.json"
    ring = PluginKeyRing(path)
    service = PluginVerificationService(ring)
    manifest = _manifest(tmp_path)
    package = tmp_path / "plugin.py"

    unverified = service.verify(manifest, key=KEY, package=package)
    assert unverified.state == "unverified"
    assert unverified.signature_valid is None
    assert any("No verification key is pinned" in warning for warning in unverified.warnings)

    ring.set(manifest.publisher, KEY)
    valid = service.verify(manifest, key=KEY, package=package)
    assert valid.state == "verified"
    assert valid.signature_valid is True and valid.package_valid is True
    assert valid.fingerprint == ring.load()[manifest.publisher]
    assert valid.errors == ()

    invalid = service.verify(_manifest(tmp_path, tampered=True), key=KEY, package=package)
    assert invalid.state == "invalid" and invalid.signature_valid is False
    assert any("signature is invalid" in error for error in invalid.errors)

    missing_key = service.verify(manifest)
    assert missing_key.state == "invalid" and missing_key.signature_valid is None

    wrong_key = service.verify(manifest, key=b"wrong-key", package=package)
    assert wrong_key.state == "invalid"
    assert any("does not match" in error for error in wrong_key.errors)

    package.write_text("tampered", encoding="utf-8")
    bad_package = service.verify(manifest, key=KEY, package=package)
    assert bad_package.state == "invalid" and bad_package.package_valid is False
    assert any("SHA-256 does not match" in error for error in bad_package.errors)


def test_unsigned_manifest_is_invalid_when_publisher_key_is_pinned(tmp_path):
    ring = PluginKeyRing(tmp_path / "keys.json")
    ring.set("Example Labs", KEY)
    service = PluginVerificationService(ring)
    manifest = replace(_manifest(tmp_path), signature="")

    result = service.verify(manifest, key=KEY)
    assert result.state == "invalid"
    assert any("unsigned" in error.lower() for error in result.errors)


def test_catalog_blocks_failed_verification_even_with_apply(tmp_path):
    catalog = tmp_path / "catalog.json"
    keys = tmp_path / "keys.json"
    key_file = tmp_path / "publisher.key"
    key_file.write_bytes(KEY)
    manifest = _manifest(tmp_path, tampered=True)
    value = {
        "manifest_version": manifest.manifest_version,
        "id": manifest.plugin_id,
        "name": manifest.name,
        "version": manifest.version,
        "publisher": manifest.publisher,
        "description": manifest.description,
        "command": list(manifest.command),
        "permissions": list(manifest.permissions),
        "sha256": manifest.sha256,
        "signature": manifest.signature,
    }
    catalog.write_text(json.dumps({"plugins": [value]}), encoding="utf-8")
    PluginKeyRing(keys).set("Example Labs", KEY)

    service = PluginCatalogService(
        catalog_path=catalog,
        trust_path=tmp_path / "trust.json",
        keyring_path=keys,
        verification_key=key_file,
    )
    entry = service.get("com.example.signed")
    assert entry is not None and entry.allowed is False
    assert entry.verification is not None and entry.verification.state == "invalid"

    target = tmp_path / "target"
    (target / ".git").mkdir(parents=True)
    plan = service.install_plan(entry, target)
    assert plan.allowed is False
    assert any("signature" in error.lower() or "sha" in error.lower() for error in plan.errors)
    assert not (target / "com.example.signed.json").exists()

    PluginTrustStore(tmp_path / "trust.json").save(["Example Labs"], require_signature=True)
    blocked = PluginCatalogService(catalog_path=catalog, trust_path=tmp_path / "trust.json").get("com.example.signed")
    assert blocked is not None and blocked.allowed is False
    assert any("verification is required" in error.lower() for error in blocked.errors)


def test_catalog_allows_verified_entry_under_signature_policy(tmp_path):
    key_file = tmp_path / "publisher.key"
    key_file.write_bytes(KEY)
    keys = tmp_path / "keys.json"
    PluginKeyRing(keys).set("Example Labs", KEY)
    PluginTrustStore(tmp_path / "trust.json").save(["Example Labs"], require_signature=True)

    manifest = _manifest(tmp_path)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps({
            "plugins": [{
                "manifest_version": manifest.manifest_version,
                "id": manifest.plugin_id,
                "name": manifest.name,
                "version": manifest.version,
                "publisher": manifest.publisher,
                "description": manifest.description,
                "command": list(manifest.command),
                "permissions": list(manifest.permissions),
                "sha256": manifest.sha256,
                "signature": manifest.signature,
            }]
        }),
        encoding="utf-8",
    )
    service = PluginCatalogService(
        catalog_path=catalog,
        trust_path=tmp_path / "trust.json",
        keyring_path=keys,
        verification_key=key_file,
    )
    entry = service.get("com.example.signed")
    assert entry is not None and entry.allowed is True
    assert entry.verification is not None and entry.verification.state == "verified"
    target = tmp_path / "target"
    (target / ".git").mkdir(parents=True)
    assert service.install_plan(entry, target).allowed is True


def test_cli_trust_is_dry_run_then_apply_and_stores_no_key_material(tmp_path, capsys):
    key_file = tmp_path / "publisher.key"
    key_file.write_bytes(KEY)
    keys = tmp_path / "keys.json"
    prefs = tmp_path / "prefs.json"
    prefs.write_text("{}", encoding="utf-8")
    common = ["--preferences", str(prefs), "--keys-file", str(keys), "--json"]

    code, out, err = _run(capsys, ["plugins", "trust", "--publisher", "Example Labs", "--key", str(key_file), *common])
    assert code == 0 and err == ""
    payload = json.loads(out)
    assert payload["mode"] == "dry-run" and payload["action"] == "pin"
    assert not keys.exists()

    code, out, _err = _run(
        capsys, ["plugins", "trust", "--publisher", "Example Labs", "--key", str(key_file), "--apply", *common]
    )
    assert code == 0 and json.loads(out)["action"] == "pin"
    assert hashlib.sha256(KEY).hexdigest() in keys.read_text(encoding="utf-8")
    assert b"publisher-key" not in keys.read_bytes()

    code, out, _err = _run(capsys, ["plugins", "trust", "--list", *common])
    assert code == 0 and json.loads(out)["publishers"][0]["publisher"] == "Example Labs"

    code, out, _err = _run(capsys, ["plugins", "trust", "--publisher", "Example Labs", "--remove", *common])
    assert code == 0 and json.loads(out)["action"] == "remove"
    assert keys.read_text(encoding="utf-8").find(hashlib.sha256(KEY).hexdigest()) >= 0

    code, out, _err = _run(
        capsys, ["plugins", "trust", "--publisher", "Example Labs", "--remove", "--apply", *common]
    )
    assert code == 0 and json.loads(out)["publishers"] == []
    assert hashlib.sha256(KEY).hexdigest() not in keys.read_text(encoding="utf-8")


def test_cli_verify_uses_local_key_and_package_digest(tmp_path, capsys):
    key_file = tmp_path / "publisher.key"
    key_file.write_bytes(KEY)
    keys = tmp_path / "keys.json"
    PluginKeyRing(keys).set("Example Labs", KEY)
    manifest = _manifest(tmp_path)
    catalog = tmp_path / "catalog.json"
    value = {
        "manifest_version": manifest.manifest_version,
        "id": manifest.plugin_id,
        "name": manifest.name,
        "version": manifest.version,
        "publisher": manifest.publisher,
        "description": manifest.description,
        "command": list(manifest.command),
        "permissions": list(manifest.permissions),
        "sha256": manifest.sha256,
        "signature": manifest.signature,
    }
    catalog.write_text(json.dumps({"plugins": [value]}), encoding="utf-8")
    prefs = tmp_path / "prefs.json"
    prefs.write_text("{}", encoding="utf-8")
    common = [
        "--preferences",
        str(prefs),
        "--keys-file",
        str(keys),
        "--catalog",
        str(catalog),
        "--key",
        str(key_file),
        "--package",
        str(tmp_path / "plugin.py"),
        "--json",
    ]

    code, out, err = _run(capsys, ["plugins", "verify", manifest.plugin_id, *common])
    assert code == 0 and err == ""
    payload = json.loads(out)
    assert payload["verification"]["state"] == "verified"
    assert payload["verification"]["signature_valid"] is True
    assert payload["verification"]["package_valid"] is True

    code, out, _err = _run(capsys, ["plugins", "verify", manifest.plugin_id, *common[:-1]])
    assert code == 0 and "Verification: verified" in out

    (tmp_path / "plugin.py").write_text("tampered", encoding="utf-8")
    code, out, _err = _run(capsys, ["plugins", "verify", manifest.plugin_id, *common])
    assert code == 1
    payload = json.loads(out)
    assert payload["verification"]["state"] == "invalid"
    assert any("SHA-256" in error for error in payload["verification"]["errors"])


def test_verification_service_has_no_process_or_network_imports():
    tree = ast.parse((ROOT / "github_command_center" / "services" / "plugin_verification.py").read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert not {"subprocess", "requests", "urllib", "socket", "webbrowser"} & imports
