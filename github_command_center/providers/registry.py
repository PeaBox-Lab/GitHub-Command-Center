"""Discovery and capability routing for external providers."""

from __future__ import annotations

import importlib.metadata as metadata
from typing import Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS, report_error
from .azure_devops import AzureDevOpsForgeProvider
from .base import ForgeProvider, ProviderInfo, Runner
from .bitbucket import BitbucketForgeProvider
from .gitea import GiteaForgeProvider
from .github import GitHubForgeProvider
from .github_enterprise import GitHubEnterpriseForgeProvider
from .gitlab import GitLabForgeProvider

ENTRY_POINT_GROUP = "gccc.providers"


class ProviderRegistry:
    """Holds providers from built-ins, explicit registration and entry points."""

    def __init__(self, runner: Runner):
        self._runner = runner
        self._forges: dict[str, ForgeProvider] = {}
        self._tools: dict[str, object] = {}
        self._launchers: dict[str, object] = {}
        self.errors: list[str] = []
        self.register_forge(GitHubForgeProvider(runner))
        self.register_forge(GitLabForgeProvider(runner))
        self.register_forge(GitHubEnterpriseForgeProvider(runner))
        self.register_forge(GiteaForgeProvider(runner))
        self.register_forge(AzureDevOpsForgeProvider(runner))
        self.register_forge(BitbucketForgeProvider(runner))

    # ------------------------------------------------------------ registration
    def register_forge(self, provider: ForgeProvider) -> None:
        self._forges[provider.info.id] = provider

    def configure_forge(self, provider_id: str, **settings) -> ForgeProvider | None:
        """Apply local connection settings to a registered forge, if supported."""

        provider = self._forges.get(provider_id)
        configure = getattr(provider, "configure", None)
        if callable(configure):
            configure(**settings)
        return provider

    def register_tool(self, provider: object) -> None:
        info: ProviderInfo = provider.info
        self._tools[info.id] = provider

    def register_launcher(self, provider: object) -> None:
        info: ProviderInfo = provider.info
        self._launchers[info.id] = provider

    # --------------------------------------------------------------- discovery
    def load_entry_points(self, group: str = ENTRY_POINT_GROUP) -> None:
        """Load third-party providers advertised by installed distributions.

        A broken optional provider must never prevent the application from
        starting; failures are recorded in ``errors`` for the UI to show.
        """
        try:
            entries: Iterable = metadata.entry_points(group=group)
        except HANDLED_EXCEPTIONS as exc:
            self.errors.append(report_error("provider discovery", exc))
            return
        for entry in entries:
            try:
                provider = entry.load()(self._runner)
                info: ProviderInfo = provider.info
                if info.kind == "forge":
                    self.register_forge(provider)
                elif info.kind == "tool":
                    self.register_tool(provider)
                elif info.kind == "app":
                    self.register_launcher(provider)
                else:
                    self.errors.append(f"Unknown provider kind '{info.kind}': {entry.name}")
            except HANDLED_EXCEPTIONS as exc:
                self.errors.append(report_error(f"loading provider {entry.name}", exc))

    # ------------------------------------------------------------------ lookup
    def forges(self) -> tuple[ForgeProvider, ...]:
        return tuple(self._forges.values())

    def available_forges(self) -> tuple[ForgeProvider, ...]:
        return tuple(provider for provider in self._forges.values() if provider.available())

    def capabilities(self, kind: str = "forge") -> tuple[str, ...]:
        source = {"forge": self._forges, "tool": self._tools, "app": self._launchers}.get(kind, {})
        found: list[str] = []
        for provider in source.values():
            for name in provider.info.capabilities:
                if name not in found:
                    found.append(name)
        return tuple(found)

    def forge(self, provider_id: str) -> ForgeProvider | None:
        return self._forges.get(provider_id)
