"""Regression coverage for local, non-secret forge connection settings."""

from __future__ import annotations

import json
import unittest

from github_command_center.services.provider_connections_service import (
    ProviderConnectionsService,
)


class ProviderConnectionsServiceTests(unittest.TestCase):
    def test_load_ignores_unknown_providers_and_secret_fields(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "connections.json"
            path.write_text(
                json.dumps(
                    {
                        "gitlab": {"hostname": "gitlab.test", "token": "secret"},
                        "unknown": {"hostname": "nope.test"},
                    }
                ),
                encoding="utf-8",
            )
            loaded = ProviderConnectionsService(path).load()
            self.assertEqual(loaded, {"gitlab": {"hostname": "gitlab.test"}})

    def test_update_is_atomic_and_filters_secrets(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "connections.json"
            service = ProviderConnectionsService(path)
            values = service.update(
                "azure_devops",
                organization="https://dev.azure.com/example",
                project="Platform",
            )
            self.assertEqual(values["azure_devops"]["project"], "Platform")
            self.assertEqual(service.settings("azure_devops")["organization"], "https://dev.azure.com/example")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), values)

            with self.assertRaisesRegex(ValueError, "Refusing to store secret"):
                service.update("azure_devops", access_token="secret-value")
            with self.assertRaisesRegex(ValueError, "Unsupported setting"):
                service.update("gitlab", project="nope")
            with self.assertRaisesRegex(ValueError, "Unknown forge"):
                service.update("unknown", hostname="example.test")

            self.assertEqual(service.settings("azure_devops")["project"], "Platform")
            service.clear("azure_devops")
            self.assertEqual(service.load(), {})

    def test_apply_pushes_settings_into_registry(self):
        import tempfile
        from pathlib import Path

        from github_command_center.providers import ProviderRegistry

        with tempfile.TemporaryDirectory() as folder:
            service = ProviderConnectionsService(Path(folder) / "connections.json")
            service.update("gitea", cli="tea", host="")
            service.update("gitlab", hostname="gitlab.example.com")
            registry = ProviderRegistry(lambda args: "[]")
            applied = service.apply(registry)
            self.assertEqual(applied["gitea"]["cli"], "tea")
            self.assertEqual(registry.forge("gitea").cli, "tea")
            self.assertEqual(registry.forge("gitlab").hostname, "gitlab.example.com")

    def test_malformed_file_falls_back_to_empty(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "connections.json"
            path.write_text("not-json", encoding="utf-8")
            self.assertEqual(ProviderConnectionsService(path).load(), {})
            path.write_text('{"github": {"token": "secret"}}', encoding="utf-8")
            self.assertEqual(ProviderConnectionsService(path).load(), {})


if __name__ == "__main__":
    unittest.main()
