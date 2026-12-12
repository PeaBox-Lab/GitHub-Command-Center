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


# Classic catalog harvested from the legacy palette in
# features/domains/workspace_productivity.py (data-only; factories resolve
# lazily in local_git_gui's namespace when launched).
_CLASSIC_COMMANDS = (
    _c("visual-commit-history", "Visual commit history", "Classic", "history graph branches", "github_command_center.local_git_gui", "CommitGraphWindow", "Classic command from the legacy catalog.", "repo"),
    _c("advanced-git-operations", "Advanced Git operations", "Classic", "rebase cherry-pick reset ignore", "github_command_center.local_git_gui", "AdvancedGitWindow", "Classic command from the legacy catalog.", "repo"),
    _c("security-center", "Security Center", "Classic", "dependabot code secret scan checksums", "github_command_center.local_git_gui", "SecurityCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-health", "Repository Health", "Classic", "quality docs governance score", "github_command_center.local_git_gui", "RepositoryHealthCenter", "Classic command from the legacy catalog.", "repo"),
    _c("worktree-center", "Worktree Center", "Classic", "parallel branches worktrees", "github_command_center.local_git_gui", "WorktreeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("compare-review", "Compare & Review", "Classic", "compare branch tag diff", "github_command_center.local_git_gui", "RepositoryCompareCenter", "Classic command from the legacy catalog.", "repo"),
    _c("backup-recovery", "Backup & Recovery", "Classic", "bundle restore checkpoint", "github_command_center.local_git_gui", "BackupRestoreCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-manager", "Repository Manager", "Classic", "multiple repositories portfolio", "github_command_center.local_git_gui", "RepositoryManager", "Classic command from the legacy catalog.", "repo"),
    _c("diagnostics", "Diagnostics", "Classic", "environment git python configuration", "github_command_center.local_git_gui", "SettingsDiagnosticsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("smart-sync-2", "Smart Sync", "Classic", "fetch pull push ahead behind", "github_command_center.local_git_gui", "SyncCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-search", "Repository Search", "Classic", "grep commit file search", "github_command_center.local_git_gui", "SearchCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-notes", "Repository Notes", "Classic", "private notes decisions", "github_command_center.local_git_gui", "RepositoryNotesCenter", "Classic command from the legacy catalog.", "repo"),
    _c("branch-cleanup", "Branch Cleanup", "Classic", "merged stale prune", "github_command_center.local_git_gui", "BranchCleanupCenter", "Classic command from the legacy catalog.", "repo"),
    _c("project-snapshot", "Project Snapshot", "Classic", "handover snapshot markdown", "github_command_center.local_git_gui", "ProjectSnapshotCenter", "Classic command from the legacy catalog.", "repo"),
    _c("patch-center", "Patch Center", "Classic", "patch apply format-patch", "github_command_center.local_git_gui", "PatchCenter", "Classic command from the legacy catalog.", "repo"),
    _c("regression-finder", "Regression Finder", "Classic", "bisect regression", "github_command_center.local_git_gui", "BisectCenter", "Classic command from the legacy catalog.", "repo"),
    _c("submodule-center", "Submodule Center", "Classic", "submodule recursive", "github_command_center.local_git_gui", "SubmoduleCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-tasks", "Repository Tasks", "Classic", "checklist tasks", "github_command_center.local_git_gui", "TaskCenter", "Classic command from the legacy catalog.", "repo"),
    _c("archive-handover", "Archive & Handover", "Classic", "zip bundle support pack", "github_command_center.local_git_gui", "ArchiveCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-hooks-manager", "Git Hooks Manager", "Classic", "hooks pre-commit commit-msg", "github_command_center.local_git_gui", "HooksCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-lfs-center", "Git LFS Center", "Classic", "large files lfs track", "github_command_center.local_git_gui", "LFSCenter", "Classic command from the legacy catalog.", "repo"),
    _c("automation-recipes", "Automation Recipes", "Classic", "automation recipes checks", "github_command_center.local_git_gui", "AutomationCenter", "Classic command from the legacy catalog.", "repo"),
    _c("identity-signing", "Identity & Signing", "Classic", "identity email gpg sign verify", "github_command_center.local_git_gui", "IdentitySigningCenter", "Classic command from the legacy catalog.", "repo"),
    _c("changelog-studio", "Changelog Studio", "Classic", "changelog release notes commits", "github_command_center.local_git_gui", "ChangelogStudio", "Classic command from the legacy catalog.", "repo"),
    _c("remote-migration-mirror", "Remote Migration & Mirror", "Classic", "remote backup mirror migration", "github_command_center.local_git_gui", "RemoteMigrationCenter", "Classic command from the legacy catalog.", "repo"),
    _c("credential-remote-hygiene", "Credential & Remote Hygiene", "Classic", "credentials helper url ssh https auth", "github_command_center.local_git_gui", "CredentialAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("release-policy-center", "Release Policy Center", "Classic", "release policy gates semver version", "github_command_center.local_git_gui", "ReleasePolicyCenter", "Classic command from the legacy catalog.", "repo"),
    _c("plugin-manager", "Plugin Manager", "Classic", "plugins extensions commands", "github_command_center.local_git_gui", "PluginManager", "Classic command from the legacy catalog.", "repo"),
    _c("batch-operations", "Batch Operations", "Classic", "batch multiple repositories portfolio", "github_command_center.local_git_gui", "BatchOperationsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-data-export", "Repository Data Export", "Classic", "export json csv commits metadata", "github_command_center.local_git_gui", "DataExportCenter", "Classic command from the legacy catalog.", "repo"),
    _c("background-jobs", "Background Jobs", "Classic", "jobs queue background cancel logs", "github_command_center.local_git_gui", "BackgroundJobsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("portfolio-history", "Portfolio History", "Classic", "sqlite portfolio history snapshots trends", "github_command_center.local_git_gui", "PortfolioHistoryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("self-test-readiness", "Self-Test & Readiness", "Classic", "self test readiness smoke diagnostics", "github_command_center.local_git_gui", "SelfTestCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-history-browser", "Repository History Browser", "Classic", "history browse tree file commit export", "github_command_center.local_git_gui", "RepositoryHistoryBrowser", "Classic command from the legacy catalog.", "repo"),
    _c("sparse-checkout", "Sparse Checkout", "Classic", "sparse checkout cone large repository folders", "github_command_center.local_git_gui", "SparseCheckoutCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-notes", "Git Notes", "Classic", "git notes annotation metadata commit", "github_command_center.local_git_gui", "GitNotesCenter", "Classic command from the legacy catalog.", "repo"),
    _c("diff-merge-tools", "Diff & Merge Tools", "Classic", "difftool mergetool vscode winmerge beyond compare kdiff3", "github_command_center.local_git_gui", "DiffMergeToolCenter", "Classic command from the legacy catalog.", "repo"),
    _c("recorded-conflict-resolution", "Recorded Conflict Resolution", "Classic", "rerere recorded resolution recurring conflict", "github_command_center.local_git_gui", "RerereCenter", "Classic command from the legacy catalog.", "repo"),
    _c("remote-branch-center", "Remote Branch Center", "Classic", "remote branch track publish rename delete", "github_command_center.local_git_gui", "RemoteBranchCenter", "Classic command from the legacy catalog.", "repo"),
    _c("ignore-attributes-studio", "Ignore & Attributes Studio", "Classic", "gitignore gitattributes check-ignore attributes", "github_command_center.local_git_gui", "IgnoreAttributesStudio", "Classic command from the legacy catalog.", "repo"),
    _c("worktree-safety", "Worktree Safety", "Classic", "worktree safety lock unlock prune", "github_command_center.local_git_gui", "WorktreeSafetyCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-doctor", "Repository Doctor", "Classic", "doctor diagnose repair status config integrity", "github_command_center.local_git_gui", "RepositoryDoctor", "Classic command from the legacy catalog.", "repo"),
    _c("tag-release-audit", "Tag & Release Audit", "Classic", "tags release audit signature remote annotated lightweight", "github_command_center.local_git_gui", "TagReleaseAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("stash-manager-pro", "Stash Manager Pro", "Classic", "stash apply pop branch drop untracked", "github_command_center.local_git_gui", "StashManagerPro", "Classic command from the legacy catalog.", "repo"),
    _c("safe-clean-center", "Safe Clean Center", "Classic", "clean untracked ignored preview delete", "github_command_center.local_git_gui", "CleanPreviewCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-size-explorer", "Repository Size Explorer", "Classic", "size large files objects lfs storage", "github_command_center.local_git_gui", "RepositorySizeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("force-with-lease-safety", "Force-with-Lease Safety", "Classic", "force with lease rewritten history push safety", "github_command_center.local_git_gui", "ForcePushSafetyCenter", "Classic command from the legacy catalog.", "repo"),
    _c("advanced-history-search", "Advanced History Search", "Classic", "pickaxe regex history search content", "github_command_center.local_git_gui", "CommitSearchPro", "Classic command from the legacy catalog.", "repo"),
    _c("git-bundle-inspector", "Git Bundle Inspector", "Classic", "bundle verify heads clone restore backup", "github_command_center.local_git_gui", "BundleInspector", "Classic command from the legacy catalog.", "repo"),
    _c("branch-protection-advisor", "Branch Protection Advisor", "Classic", "branch protection rules review checks github", "github_command_center.local_git_gui", "BranchProtectionAdvisor", "Classic command from the legacy catalog.", "repo"),
    _c("repository-favorites", "Repository Favorites", "Classic", "favorites groups repositories portfolio", "github_command_center.local_git_gui", "RepositoryFavoritesCenter", "Classic command from the legacy catalog.", "repo"),
    _c("async-git-operations", "Async Git Operations", "Classic", "async background fetch fsck maintenance gc cancel progress", "github_command_center.local_git_gui", "AsyncOperationsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("developer-toolbox", "Developer Toolbox", "Classic", "developer patch whitespace changed files commit diagnostics", "github_command_center.local_git_gui", "DeveloperToolboxCenter", "Classic command from the legacy catalog.", "repo"),
    _c("patch-series", "Patch Series", "Classic", "patch series format patch export", "github_command_center.local_git_gui", "PatchSeriesCenter", "Classic command from the legacy catalog.", "repo"),
    _c("build-validation-runner", "Build & Validation Runner", "Classic", "developer build test compile quality", "github_command_center.local_git_gui", "BuildCommandCenter", "Classic command from the legacy catalog.", "repo"),
    _c("developer-artifacts", "Developer Artifacts", "Classic", "developer source archive manifest export", "github_command_center.local_git_gui", "DevArtifactCenter", "Classic command from the legacy catalog.", "repo"),
    _c("stash-diff-conflict-preview", "Stash Diff & Conflict Preview", "Classic", "stash diff conflict preview merge tree risk", "github_command_center.local_git_gui", "StashConflictPreviewCenter", "Classic command from the legacy catalog.", "repo"),
    _c("commit-template-center", "Commit Template Center", "Classic", "commit template message conventional", "github_command_center.local_git_gui", "CommitTemplateCenter", "Classic command from the legacy catalog.", "repo"),
    _c("patch-queue-center", "Patch Queue Center", "Classic", "patch queue git am mailbox continue abort", "github_command_center.local_git_gui", "PatchQueueCenter", "Classic command from the legacy catalog.", "repo"),
    _c("hook-audit-center", "Hook Audit Center", "Classic", "hooks audit executable provenance precommit", "github_command_center.local_git_gui", "HookAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("merge-preview-center", "Merge Preview Center", "Classic", "merge preview merge-tree conflict impact", "github_command_center.local_git_gui", "MergePreviewCenter", "Classic command from the legacy catalog.", "repo"),
    _c("reset-recovery-planner", "Reset & Recovery Planner", "Classic", "reset soft mixed hard recovery backup", "github_command_center.local_git_gui", "ResetRecoveryPlanner", "Classic command from the legacy catalog.", "repo"),
    _c("git-configuration-center", "Git Configuration Center", "Classic", "git config local global origin scope", "github_command_center.local_git_gui", "GitConfigCenter", "Classic command from the legacy catalog.", "repo"),
    _c("cherry-pick-queue", "Cherry-Pick Queue", "Classic", "cherry pick queue commits continue abort", "github_command_center.local_git_gui", "CherryPickQueueCenter", "Classic command from the legacy catalog.", "repo"),
    _c("release-asset-integrity", "Release Asset Integrity", "Classic", "release asset sha256 checksum verify", "github_command_center.local_git_gui", "ReleaseAssetIntegrityCenter", "Classic command from the legacy catalog.", "repo"),
    _c("local-release-archive", "Local Release Archive", "Classic", "release archive source zip bundle checksums metadata", "github_command_center.local_git_gui", "LocalReleaseArchiveCenter", "Classic command from the legacy catalog.", "repo"),
    _c("signature-audit", "Signature Audit", "Classic", "signature audit signed commits verification gpg", "github_command_center.local_git_gui", "CommitSignatureAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("release-comparison", "Release Comparison", "Classic", "release compare tags commits files diff", "github_command_center.local_git_gui", "ReleaseCompareCenter", "Classic command from the legacy catalog.", "repo"),
    _c("safe-branch-delete", "Safe Branch Delete", "Classic", "safe branch delete merged worktree upstream", "github_command_center.local_git_gui", "SafeDeleteBranchWizard", "Classic command from the legacy catalog.", "repo"),
    _c("pull-strategy-advisor", "Pull Strategy Advisor", "Classic", "pull strategy merge rebase fast forward ahead behind", "github_command_center.local_git_gui", "PullRebaseAdvisor", "Classic command from the legacy catalog.", "repo"),
    _c("detached-head-recovery", "Detached HEAD Recovery", "Classic", "detached head recovery branch switch", "github_command_center.local_git_gui", "DetachedHeadRecoveryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-state-export", "Repository State Export", "Classic", "repository state export json markdown audit", "github_command_center.local_git_gui", "RepositoryStateExportCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-rules-audit", "Repository Rules Audit", "Classic", "repository rules governance docs codeowners workflows", "github_command_center.local_git_gui", "RepositoryRulesCenter", "Classic command from the legacy catalog.", "repo"),
    _c("commit-range-exporter", "Commit Range Exporter", "Classic", "commit range patches bundle markdown export", "github_command_center.local_git_gui", "CommitRangeExporter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-onboarding", "Repository Onboarding", "Classic", "repository onboarding starter readme governance", "github_command_center.local_git_gui", "RepositoryOnboardingCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-audit-pack", "Repository Audit Pack", "Classic", "audit pack evidence status remotes fsck config", "github_command_center.local_git_gui", "RepositoryAuditPackCenter", "Classic command from the legacy catalog.", "repo"),
    _c("safety-branch-manager", "Safety Branch Manager", "Classic", "backup safety branch gccc cleanup recovery", "github_command_center.local_git_gui", "BackupBranchManager", "Classic command from the legacy catalog.", "repo"),
    _c("upstream-health", "Upstream Health", "Classic", "upstream health broken branch remote divergence", "github_command_center.local_git_gui", "UpstreamHealthCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-locator", "Repository Locator", "Classic", "repository locator scan workspace find repositories", "github_command_center.local_git_gui", "RepositoryLocatorCenter", "Classic command from the legacy catalog.", "repo"),
    _c("blame-explorer", "Blame Explorer", "Classic", "blame line author commit inspector", "github_command_center.local_git_gui", "BlameExplorerCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-object-inspector", "Git Object Inspector", "Classic", "git object cat-file tree plumbing inspect", "github_command_center.local_git_gui", "CommitObjectCenter", "Classic command from the legacy catalog.", "repo"),
    _c("automated-bisect", "Automated Bisect", "Classic", "bisect run regression automated test command", "github_command_center.local_git_gui", "BisectAutomationCenter", "Classic command from the legacy catalog.", "repo"),
    _c("revision-archive", "Revision Archive", "Classic", "archive revision zip subdirectory export", "github_command_center.local_git_gui", "RevisionArchiveCenter", "Classic command from the legacy catalog.", "repo"),
    _c("commit-metadata-inspector", "Commit Metadata Inspector", "Classic", "commit metadata author committer parents signature tree", "github_command_center.local_git_gui", "CommitMetadataCenter", "Classic command from the legacy catalog.", "repo"),
    _c("dangling-object-recovery", "Dangling Object Recovery", "Classic", "dangling unreachable commit fsck recovery lost objects", "github_command_center.local_git_gui", "DanglingObjectRecoveryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("contributor-mailmap", "Contributor Mailmap", "Classic", "mailmap contributors identities author email canonical", "github_command_center.local_git_gui", "MailmapCenter", "Classic command from the legacy catalog.", "repo"),
    _c("patch-identity-comparator", "Patch Identity Comparator", "Classic", "patch id duplicate cherry equivalent rebased commit", "github_command_center.local_git_gui", "PatchIdCenter", "Classic command from the legacy catalog.", "repo"),
    _c("credential-redaction-audit", "Credential Redaction Audit", "Classic", "credential secret token redaction audit security", "github_command_center.local_git_gui", "CredentialRedactionAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("ref-consistency", "Ref Consistency", "Classic", "ref consistency symbolic head connectivity refs", "github_command_center.local_git_gui", "RefConsistencyCenter", "Classic command from the legacy catalog.", "repo"),
    _c("release-branch-planner", "Release Branch Planner", "Classic", "release branch planner create base switch", "github_command_center.local_git_gui", "ReleaseBranchPlanner", "Classic command from the legacy catalog.", "repo"),
    _c("switch-restore", "Switch & Restore", "Classic", "git switch restore source staged worktree", "github_command_center.local_git_gui", "GitSwitchRestoreCenter", "Classic command from the legacy catalog.", "repo"),
    _c("rebase-state-inspector", "Rebase State Inspector", "Classic", "rebase state todo continue skip abort conflicts", "github_command_center.local_git_gui", "RebaseStateCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-describe-version", "Git Describe & Version", "Classic", "git describe version tag dirty release", "github_command_center.local_git_gui", "GitDescribeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("worktree-repair", "Worktree Repair", "Classic", "worktree repair prune stale metadata", "github_command_center.local_git_gui", "GitWorktreeRepairCenter", "Classic command from the legacy catalog.", "repo"),
    _c("tag-manager-pro", "Tag Manager Pro", "Classic", "tag annotated signed push verify delete remote", "github_command_center.local_git_gui", "TagManagerPro", "Classic command from the legacy catalog.", "repo"),
    _c("pathspec-explorer", "Pathspec Explorer", "Classic", "pathspec glob exclude files changed preview", "github_command_center.local_git_gui", "GitPathspecCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-grep-studio", "Git Grep Studio", "Classic", "grep repository regex fixed historical content search", "github_command_center.local_git_gui", "GitGrepStudio", "Classic command from the legacy catalog.", "repo"),
    _c("tree-comparison", "Tree Comparison", "Classic", "tree compare dirstat rename files refs", "github_command_center.local_git_gui", "ArchiveCompareCenter", "Classic command from the legacy catalog.", "repo"),
    _c("remote-url-audit", "Remote URL Audit", "Classic", "remote url fetch push fork upstream audit", "github_command_center.local_git_gui", "RemoteUrlAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-replace-center", "Git Replace Center", "Classic", "git replace object local ref graft", "github_command_center.local_git_gui", "GitReplaceCenter", "Classic command from the legacy catalog.", "repo"),
    _c("merge-base-explorer", "Merge Base Explorer", "Classic", "merge base fork point ancestor independent", "github_command_center.local_git_gui", "MergeBaseExplorer", "Classic command from the legacy catalog.", "repo"),
    _c("commit-reachability-explorer", "Commit Reachability Explorer", "Classic", "branch contains tag contains no merged reachability", "github_command_center.local_git_gui", "BranchContainsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("revert-queue", "Revert Queue", "Classic", "revert queue commits continue abort backup", "github_command_center.local_git_gui", "RevertQueueCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-log-query-builder", "Git Log Query Builder", "Classic", "git log author date path grep merges query", "github_command_center.local_git_gui", "GitLogQueryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-index-inspector", "Git Index Inspector", "Classic", "index staging area stages blobs flags unstage", "github_command_center.local_git_gui", "IndexInspectorCenter", "Classic command from the legacy catalog.", "repo"),
    _c("merge-commit-revert", "Merge Commit Revert", "Classic", "merge commit revert mainline parent protected", "github_command_center.local_git_gui", "MergeCommitRevertCenter", "Classic command from the legacy catalog.", "repo"),
    _c("commit-graph-pack-index", "Commit Graph & Pack Index", "Classic", "commit graph multi pack index bitmap maintenance", "github_command_center.local_git_gui", "CommitGraphMaintenanceCenter", "Classic command from the legacy catalog.", "repo"),
    _c("diff-algorithm-lab", "Diff Algorithm Lab", "Classic", "diff algorithm myers patience histogram minimal word diff", "github_command_center.local_git_gui", "DiffAlgorithmCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-subtree-center", "Git Subtree Center", "Classic", "git subtree vendor split add pull push", "github_command_center.local_git_gui", "SubtreeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("history-rewrite-advisor", "History Rewrite Advisor", "Classic", "filter repo history rewrite remove secret large file", "github_command_center.local_git_gui", "GitFilterRepoAdvisor", "Classic command from the legacy catalog.", "repo"),
    _c("attributes-audit", "Attributes Audit", "Classic", "gitattributes audit binary lfs text eol diff merge", "github_command_center.local_git_gui", "AttributesAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("range-diff-center", "Range-Diff Center", "Classic", "range diff rebase patch series compare", "github_command_center.local_git_gui", "GitRangeDiffCenter", "Classic command from the legacy catalog.", "repo"),
    _c("refspec-lab", "Refspec Lab", "Classic", "refspec fetch push dry run remote mapping", "github_command_center.local_git_gui", "RefspecLabCenter", "Classic command from the legacy catalog.", "repo"),
    _c("git-notes-merge", "Git Notes Merge", "Classic", "git notes merge union manual ours theirs", "github_command_center.local_git_gui", "GitNotesMergeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("merge-strategy-lab", "Merge Strategy Lab", "Classic", "merge strategy ort recursive ours theirs subtree preview", "github_command_center.local_git_gui", "MergeStrategyLabCenter", "Classic command from the legacy catalog.", "repo"),
    _c("config-include-inspector", "Config Include Inspector", "Classic", "git config include includeif origins scopes", "github_command_center.local_git_gui", "ConfigIncludeCenter", "Classic command from the legacy catalog.", "repo"),
    _c("pack-inventory", "Pack Inventory", "Classic", "pack inventory verify-pack large blobs objects", "github_command_center.local_git_gui", "PackInventoryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("change-statistics", "Change Statistics", "Classic", "change statistics churn authors extensions range", "github_command_center.local_git_gui", "ChangeStatisticsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("conflict-stage-explorer", "Conflict Stage Explorer", "Classic", "conflict stages base ours theirs index", "github_command_center.local_git_gui", "ConflictStageExplorer", "Classic command from the legacy catalog.", "repo"),
    _c("branch-rename-planner", "Branch Rename Planner", "Classic", "branch rename remote upstream protected", "github_command_center.local_git_gui", "BranchRenamePlanner", "Classic command from the legacy catalog.", "repo"),
    _c("lost-found-center", "Lost & Found Center", "Classic", "lost found fsck recovery commit object", "github_command_center.local_git_gui", "LostFoundCenter", "Classic command from the legacy catalog.", "repo"),
    _c("shallow-repository-center", "Shallow Repository Center", "Classic", "shallow clone deepen unshallow history tags", "github_command_center.local_git_gui", "ShallowRepositoryCenter", "Classic command from the legacy catalog.", "repo"),
    _c("status-porcelain-explorer", "Status Porcelain Explorer", "Classic", "status porcelain v2 automation records", "github_command_center.local_git_gui", "StatusPorcelainCenter", "Classic command from the legacy catalog.", "repo"),
    _c("sparse-index-center", "Sparse Index Center", "Classic", "sparse index checkout performance large repository", "github_command_center.local_git_gui", "GitSparseIndexCenter", "Classic command from the legacy catalog.", "repo"),
    _c("maintenance-schedule", "Maintenance Schedule", "Classic", "maintenance schedule register strategy incremental geometric", "github_command_center.local_git_gui", "GitMaintenanceScheduleCenter", "Classic command from the legacy catalog.", "repo"),
    _c("repository-format-inspector", "Repository Format Inspector", "Classic", "repository format sha1 sha256 ref storage extensions compatibility", "github_command_center.local_git_gui", "ObjectFormatCenter", "Classic command from the legacy catalog.", "repo"),
    _c("selective-clean", "Selective Clean", "Classic", "clean selective untracked ignored preview", "github_command_center.local_git_gui", "GitCleanInteractiveCenter", "Classic command from the legacy catalog.", "repo"),
    _c("file-evolution", "File Evolution", "Classic", "file evolution history rename content export", "github_command_center.local_git_gui", "FileEvolutionCenter", "Classic command from the legacy catalog.", "repo"),
    _c("remote-details", "Remote Details", "Classic", "remote show tracking stale branches details", "github_command_center.local_git_gui", "GitRemoteShowCenter", "Classic command from the legacy catalog.", "repo"),
    _c("protocol-diagnostics", "Protocol Diagnostics", "Classic", "git protocol v2 packet trace remote capabilities", "github_command_center.local_git_gui", "ProtocolDiagnosticsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("object-alternates-inspector", "Object Alternates Inspector", "Classic", "object alternates shared clone dissociate repack", "github_command_center.local_git_gui", "AlternatesInspectorCenter", "Classic command from the legacy catalog.", "repo"),
    _c("eol-normalization", "EOL Normalization", "Classic", "eol line ending autocrlf gitattributes renormalize", "github_command_center.local_git_gui", "EolNormalizationCenter", "Classic command from the legacy catalog.", "repo"),
    _c("commit-message-audit", "Commit Message Audit", "Classic", "commit message audit conventional quality subject", "github_command_center.local_git_gui", "CommitMessageAuditCenter", "Classic command from the legacy catalog.", "repo"),
    _c("revision-manifest", "Revision Manifest", "Classic", "revision manifest tree blob verify archive integrity", "github_command_center.local_git_gui", "GitArchiveManifestCenter", "Classic command from the legacy catalog.", "repo"),
    _c("branch-descriptions", "Branch Descriptions", "Classic", "branch description config local metadata purpose", "github_command_center.local_git_gui", "BranchDescriptionCenter", "Classic command from the legacy catalog.", "repo"),
    _c("selective-stash", "Selective Stash", "Classic", "stash selective pathspec keep index untracked", "github_command_center.local_git_gui", "SelectiveStashCenter", "Classic command from the legacy catalog.", "repo"),
    _c("worktree-move", "Worktree Move", "Classic", "worktree move relocate repair linked", "github_command_center.local_git_gui", "WorktreeMoveCenter", "Classic command from the legacy catalog.", "repo"),
    _c("config-snapshot-compare", "Config Snapshot Compare", "Classic", "git config snapshot compare diff origin scope", "github_command_center.local_git_gui", "ConfigSnapshotCompareCenter", "Classic command from the legacy catalog.", "repo"),
    _c("fixup-squash-commits", "Fixup & Squash Commits", "Classic", "fixup squash amend autosquash staged commit", "github_command_center.local_git_gui", "CommitFixupCenter", "Classic command from the legacy catalog.", "repo"),
    _c("tracked-file-flags", "Tracked File Flags", "Classic", "assume unchanged skip worktree update index flags", "github_command_center.local_git_gui", "TrackedFileFlagsCenter", "Classic command from the legacy catalog.", "repo"),
    _c("revision-walk-lab", "Revision Walk Lab", "Classic", "revision walk topology ancestry first parent boundary order", "github_command_center.local_git_gui", "RevisionWalkCenter", "Classic command from the legacy catalog.", "repo"),
    _c("show-branch-explorer", "Show-Branch Explorer", "Classic", "show branch topology comparison multiple refs", "github_command_center.local_git_gui", "GitShowBranchCenter", "Classic command from the legacy catalog.", "repo"),
    _c("name-rev-explorer", "Name-Rev Explorer", "Classic", "name rev human readable commit object tags", "github_command_center.local_git_gui", "GitNameRevCenter", "Classic command from the legacy catalog.", "repo"),
    _c("object-growth-tracker", "Object Growth Tracker", "Classic", "count objects growth trend packs garbage maintenance", "github_command_center.local_git_gui", "GitCountObjectsTrendCenter", "Classic command from the legacy catalog.", "repo"),
    _c("ref-verification", "Ref Verification", "Classic", "verify ref symbolic peel reflog object", "github_command_center.local_git_gui", "GitVerifyRefCenter", "Classic command from the legacy catalog.", "repo"),
    _c("ignore-rule-batch-tester", "Ignore Rule Batch Tester", "Classic", "check ignore batch verbose provenance patterns", "github_command_center.local_git_gui", "GitCheckIgnoreBatchCenter", "Classic command from the legacy catalog.", "repo"),
)

COMMANDS: tuple[CommandSpec, ...] = _COMMANDS + _CLASSIC_COMMANDS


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
