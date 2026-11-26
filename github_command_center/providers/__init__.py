"""Provider layer: one adapter, many surfaces.

Imports stay lazy so headless model tests do not need optional dependencies.
"""

from __future__ import annotations

__all__ = [
    "AppLauncher",
    "ForgeProvider",
    "GitHubForgeProvider",
    "GitLabForgeProvider",
    "ProviderInfo",
    "ProviderRegistry",
    "ToolProvider",
]


def __getattr__(name):
    if name in ("AppLauncher", "ForgeProvider", "ProviderInfo", "ToolProvider"):
        from . import base

        return getattr(base, name)
    if name == "GitHubForgeProvider":
        from .github import GitHubForgeProvider

        return GitHubForgeProvider
    if name == "GitLabForgeProvider":
        from .gitlab import GitLabForgeProvider

        return GitLabForgeProvider
    if name == "ProviderRegistry":
        from .registry import ProviderRegistry

        return ProviderRegistry
    raise AttributeError(name)
