"""Capability-aware command catalog for the modern command center.

The catalog is deliberately free of tkinter. It is used by the command
palette, the Tools view and (later) the CLI/MCP surfaces, so adding a surface
never means duplicating the command list.

Entries point at existing ``centers`` classes by dotted path and are imported
only when launched. This keeps startup fast and lets a missing optional tool
 degrade into a clear message instead of a crash.
"""

from __future__ import annotations

import importlib
import shutil
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CommandSpec:
    id: str
    label: str
    category: str
    keywords: str
    module: str
    factory: str
    help: str = ""
    capability: str = "repo"

    @property
    def search_text(self) -> str:
        return f"{self.label} {self.category} {self.keywords} {self.help}".lower()

    def available(self) -> bool:
        if self.capability == "gh":
            return shutil.which("gh") is not None
        if self.capability == "keyring":
            try:
                import keyring  # noqa: F401
            except ImportError:
                return False
        return True

    def unavailable_reason(self) -> str:
        return {
            "gh": "Requires GitHub CLI (gh) — install it or sign in with 'gh auth login'.",
            "keyring": "Requires the optional 'keyring' package.",
        }.get(self.capability, "Not available on this machine.")

    def resolve(self):
        module = importlib.import_module(self.module)
        return getattr(module, self.factory)


def _c(
    id: str,
    label: str,
    category: str,
    keywords: str,
    module: str,
    factory: str,
    help: str = "",
    capability: str = "repo",
) -> CommandSpec:
    return CommandSpec(id, label, category, keywords, module, factory, help, capability)


_COMMANDS = (
    # Daily work
    _c("changes", "Review changes", "Daily", "status stage commit diff hunk", "github_command_center.centers.changes", "ChangesCenterV2", "See every change and stage exactly what you want."),
    _c("visual-diff", "Visual diff", "Daily", "diff compare side by side word", "github_command_center.centers.visual_diff", "VisualDiffCenter", "Readable side-by-side diffs with word-level highlighting."),
    _c("partial-staging", "Stage part of a file", "Daily", "hunk patch partial stage line", "github_command_center.features.domains.workspace_staging", "PartialStagingCenter", "Stage individual hunks instead of whole files."),
    _c("commit-message", "Commit message studio", "Daily", "commit conventional message", "github_command_center.features.domains.workspace_automation", "CommitMessageStudio", "Write consistent commit messages."),
    _c("stash", "Stash workbench", "Daily", "stash save pop apply selective", "github_command_center.centers.git_productivity", "StashWorkbenchCenter", "Preview and selectively apply stashes."),
    # History & inspection
    _c("graph", "Visual commit history", "History", "graph log history branches", "github_command_center.centers.git_productivity", "GitLogVisualizerCenter", "Explore commits as a graph."),
    _c("history", "Commit inspector", "History", "blame file history commit", "github_command_center.centers.history", "HistoryCenterV2", "Inspect commits, files and blame."),
    _c("graph-filter", "Filter commit graph", "History", "graph filter author date", "github_command_center.centers.git_productivity", "CommitGraphFilterCenter", "Narrow the graph by author, date or text."),
    _c("ref-compare", "Compare refs", "History", "compare branch tag range diff", "github_command_center.centers.developer", "RefCompareCenter", "Compare branches, tags and commits."),
    _c("revision-explain", "Explain a revision", "History", "explain why commit reachability", "github_command_center.centers.developer", "RevisionExplainCenter", "Understand how a commit is reachable."),
    _c("object-query", "Git object query", "History", "object cat-file plumbing inspect", "github_command_center.centers.developer", "GitObjectQueryCenter", "Inspect raw Git objects."),
    # Branches & worktrees
    _c("branches", "Branch dashboard", "Branches", "branch upstream ahead behind delete", "github_command_center.centers.branches", "BranchDashboardV2", "Manage local and remote branches safely."),
    _c("worktrees", "Worktree workbench", "Branches", "worktree parallel branch", "github_command_center.centers.git_productivity", "WorktreeWorkbenchCenter", "Create and clean up worktrees."),
    _c("rebase", "Interactive rebase", "Branches", "rebase squash fixup reword drop", "github_command_center.features.domains.workspace_staging", "InteractiveRebaseEditor", "Reorder, squash and rewrite commits with a preview."),
    _c("all-refs", "All refs browser", "Branches", "refs tags remotes branches", "github_command_center.features.domains.repository_history", "UnifiedRefBrowser", "Browse every reference in one place."),
    # Sync
    _c("smart-sync", "Smart sync", "Sync", "fetch pull push ahead behind", "github_command_center.centers.sync", "AsyncPushPullCenter", "Fetch, pull and push without blocking the UI."),
    _c("fetch-preview", "Fetch preview", "Sync", "fetch prune preview dry run", "github_command_center.centers.sync", "AsyncFetchCenter", "See what fetch/prune would change first."),
    _c("remote-prune", "Remote prune audit", "Sync", "prune stale remote branches", "github_command_center.centers.sync", "AsyncRemotePruneCenter", "Review stale remote-tracking branches."),
    _c("maintenance", "Repository maintenance", "Sync", "gc fsck pack clean", "github_command_center.centers.sync", "AsyncMaintenanceCenter", "Run Git housekeeping safely."),
    _c("submodules", "Submodules", "Sync", "submodule recursive update", "github_command_center.centers.sync", "AsyncSubmoduleCenter", "Manage submodules across the tree."),
    _c("lfs", "Git LFS", "Sync", "large files lfs track", "github_command_center.centers.sync", "AsyncLFSCenter", "Track and verify large files."),
    _c("clone", "Clone a repository", "Sync", "clone url workspace", "github_command_center.centers.sync", "AsyncCloneCenter", "Clone into your workspace.", "none"),
    _c("bundles", "Bundle & archive", "Sync", "bundle backup archive transfer", "github_command_center.centers.backup", "AsyncBundleCenter", "Create and verify portable bundles."),
    # Collaboration / forges
    _c("forge-connections", "Configure forge connections", "Forge", "connect forge github gitlab gitea azure self hosted", "github_command_center.ui.forge_connections", "ForgeConnectionsCenter", "Set local host and project context for each forge.", "none"),
    _c("pull-requests", "Pull requests", "Forge", "pr review merge github", "github_command_center.centers.github", "AsyncGitHubWorkflowCenter", "Review and merge pull requests.", "gh"),
    _c("actions", "Actions & workflows", "Forge", "actions workflow ci runs dispatch", "github_command_center.centers.github", "AsyncGitHubWorkflowCenter", "Watch and re-run workflow runs.", "gh"),
    _c("security", "Security alerts", "Forge", "dependabot code scanning secret", "github_command_center.centers.github", "AsyncGitHubCenter", "Review dependency and code-scanning alerts.", "gh"),
    _c("releases", "Releases", "Forge", "release tag publish assets", "github_command_center.centers.release", "ReleasePublishCenterV2", "Prepare and publish releases."),
    _c("release-evidence", "Release evidence", "Forge", "evidence approval audit", "github_command_center.centers.release", "ReleaseEvidenceV2", "Collect sign-off evidence for a release."),
    # Quality & recovery
    _c("review", "Pre-commit review", "Quality", "review stage checks quality", "github_command_center.centers.review", "ReviewCenterV2", "Check your change before committing."),
    _c("conflicts", "Resolve conflicts", "Quality", "merge conflict ours theirs", "github_command_center.features.domains.workspace_graph", "ConflictResolver", "Work through conflicted files."),
    _c("health", "Repository health", "Quality", "health governance docs score", "github_command_center.centers.readiness_center", "PublicReleaseReadinessCenter", "Read-only health and readiness checks."),
    _c("quality", "Developer quality tools", "Quality", "pytest ruff bandit pip-audit", "github_command_center.centers.developer", "DevQualityCenter", "Run tests and static checks from one place."),
    _c("code-search", "Search code", "Quality", "grep search commit file", "github_command_center.centers.developer", "CodeSearchCenter", "Search tracked files and history."),
    _c("metrics", "Repository metrics", "Quality", "metrics contributors activity", "github_command_center.centers.developer", "RepositoryMetricsCenter", "Understand activity and contributors."),
    _c("recovery", "Recovery center", "Recover", "reflog lost commit restore reset", "github_command_center.centers.recovery", "RecoveryDashboardV2", "Find and restore lost work safely."),
    _c("backup-restore", "Backup & restore", "Recover", "backup restore checkpoint bundle", "github_command_center.centers.recovery", "RecoveryDashboardV2", "Safety branches and restore points."),
    # Workspace & settings
    _c("setup-workspace", "Set up workspace", "Workspace", "onboarding setup workspace root discover repositories", "github_command_center.ui.onboarding", "WorkspaceSetupCenter", "Choose where your projects live and review their health.", "none"),
    _c("workspaces", "Workspace profiles", "Workspace", "workspace profile import export", "github_command_center.centers.workspace_profiles", "WorkspaceProfileCenter", "Save and switch sets of repositories.", "none"),
    _c("workspace-groups", "Workspace groups", "Workspace", "workspace group tag nested root repository import export git tracked share", "github_command_center.centers.workspace_groups", "WorkspaceGroupsCenter", "Define, apply and share named groups of related repositories.", "none"),
    _c("task-workspaces", "Task workspaces", "Workspace", "task workspace worktree branch code-workspace isolated plan create multi repository", "github_command_center.ui.task_workspaces", "TaskWorkspacesCenter", "Create isolated worktrees and an editor workspace for one task.", "none"),
    _c("agent-readiness", "Agent readiness", "Workspace", "agent enabled agents md claude copilot cursor aider gemini windsurf config detect local", "github_command_center.ui.agent_readiness", "AgentReadinessCenter", "Detect agent instruction files across the local portfolio.", "none"),
    _c("agent-attribution", "Agent attribution", "Workspace", "agent authored commits co-authored-by generated-by trailer bot dependabot percent local history", "github_command_center.ui.agent_attribution", "AgentAttributionCenter", "Measure agent-authored commits from local Git trailers.", "none"),
    _c("agent-prompts", "Agent prompt library", "Workspace", "prompt recipe template agent claude copilot cursor aider gemini task branch local reusable", "github_command_center.ui.agent_prompts", "AgentPromptLibraryCenter", "Save and reuse local prompts for coding agents.", "none"),
    _c("agent-sessions", "Agent sessions", "Workspace", "agent session log claude codex copilot gemini aider local activity tail recent", "github_command_center.ui.agent_sessions", "AgentSessionsCenter", "Read recent agent activity from local logs.", "none"),
    _c("mcp-audit", "MCP activity", "Workspace", "mcp audit tool calls agent invoked local log approvals review", "github_command_center.ui.mcp_audit", "McpAuditCenter", "Review local MCP tool calls captured in the audit log.", "none"),
    _c("fleet", "Fleet operations", "Workspace", "fleet multi repository batch status fetch pull push checkout dry run plan", "github_command_center.ui.fleet_operations", "FleetOperationsCenter", "Plan or run safe Git operations across many repositories.", "none"),
    _c("dashboard", "Operations dashboard", "Workspace", "dashboard next action portfolio", "github_command_center.features.domains.workspace_operations", "RepositoryDashboardCenter", "A status overview across your work.", "none"),
    _c("plugins", "Plugin manager", "Workspace", "plugins extensions trust permissions", "github_command_center.centers.plugin_security_center", "PluginSecurityCenter", "Review and manage trusted extensions.", "none"),
    _c("accessibility", "Accessibility", "Workspace", "contrast font motion focus", "github_command_center.centers.accessibility_center", "AccessibilityCenter", "Adjust the interface to how you work.", "none"),
    _c("preferences", "Preferences", "Workspace", "settings theme defaults", "github_command_center.features.domains.workspace_operations", "PreferencesCenter", "Application defaults and appearance.", "none"),
    _c("update", "Updates", "Workspace", "update verify checksum release", "github_command_center.centers.update", "UpdateCenter", "Check and verify application updates.", "none"),
    _c("all-commands", "All classic commands", "Workspace", "classic palette full list 193", "github_command_center.features.domains.workspace_productivity", "CommandPalette", "Open the full legacy command list.", "none"),
)

COMMANDS: tuple[CommandSpec, ...] = _COMMANDS


def categories() -> list[str]:
    seen: list[str] = []
    for command in COMMANDS:
        if command.category not in seen:
            seen.append(command.category)
    return seen


def get(command_id: str) -> CommandSpec | None:
    return next((command for command in COMMANDS if command.id == command_id), None)


def fuzzy_score(text: str, query: str) -> int:
    """Small deterministic fuzzy score: exact > prefix > word start > subsequence.

    Returns ``-1`` when the query is not a subsequence of *text*.
    """
    text = text.lower()
    query = query.lower().strip()
    if not query:
        return 0
    exact = text.find(query)
    if exact >= 0:
        return 1000 - exact
    words = [word for word in text.replace("/", " ").replace("-", " ").split() if word]
    if any(word.startswith(query) for word in words):
        return 600
    cursor = 0
    score = 0
    for char in query:
        position = text.find(char, cursor)
        if position < 0:
            return -1
        score += 10 if position == cursor else 4
        cursor = position + 1
    return score


def search(query: str = "", *, category: str | None = None) -> list[CommandSpec]:
    query = query.strip()
    results: list[tuple[int, CommandSpec]] = []
    for command in COMMANDS:
        if category and command.category != category:
            continue
        score = fuzzy_score(command.search_text, query)
        if score >= 0:
            results.append((score, command))
    results.sort(key=lambda pair: (-pair[0], pair[1].label.lower()))
    return [command for _, command in results]
