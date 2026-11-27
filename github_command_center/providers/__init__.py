"""Provider layer: one adapter, many surfaces.

Imports stay lazy so headless model tests do not need optional dependencies.
"""

from __future__ import annotations

__all__ = [
    "AppLauncher",
    "AzureDevOpsForgeProvider",
    "BitbucketForgeProvider",
    "ForgeProvider",
    "GiteaForgeProvider",
    "GitHubEnterpriseForgeProvider",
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
    if name == "AzureDevOpsForgeProvider":
        from .azure_devops import AzureDevOpsForgeProvider

        return AzureDevOpsForgeProvider
    if name == "BitbucketForgeProvider":
        from .bitbucket import BitbucketForgeProvider

        return BitbucketForgeProvider
    if name == "GiteaForgeProvider":
        from .gitea import GiteaForgeProvider

        return GiteaForgeProvider
    if name == "GitHubEnterpriseForgeProvider":
        from .github_enterprise import GitHubEnterpriseForgeProvider

        return GitHubEnterpriseForgeProvider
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
