# GitHub Command Center v3.125.0

A Python desktop application that brings everyday Git work, advanced repository engineering, GitHub workflows, recovery, release tooling, and developer utilities into one user-friendly command center.

**Local-first. Forge-agnostic. Agent-aware.** One free desktop app for daily commits, deep repository surgery and recovery, pull requests across every forge, and AI-agent work - with no account, no telemetry and no subscription. Local Git works fully offline; forge features load only when you press a button, through the forge's own CLI (`gh`, `glab`, ...), so credentials never touch GCC.

## Why GitHub Command Center

| | GitHub Command Center | GitHub Desktop | GitKraken |
|---|---|---|---|
| Price | Free, MIT, open source | Free | Subscription for private repos |
| Account / telemetry | None | GitHub account optional | Account at onboarding |
| Forges | GitHub, GitLab, Gitea/Forgejo, Bitbucket, Azure DevOps, self-hosted | GitHub only | Multi-forge (paid tiers for self-hosted) |
| Deep Git & recovery | Commit graph, hunk staging, reflog/dangling-object recovery, worktrees | Basic operations | Graph and merge tool |
| Agent-aware | Agent config detection, session/attribution reports, local MCP server | Copilot only | Paid AI |
| Surfaces | Desktop GUI + `gccc` CLI + `gccc-tui` + MCP, one engine | GUI | GUI + CLI (paid) |

### What it does not do

- No account, cloud sync, telemetry or activation tracking - ever.
- No forge writes from the GUI yet: comments, close/merge, admin, secrets and raw API access stay in your forge CLI until they ship with dry-run, confirmation and a credential-boundary design.
- No agent is ever launched by GCC; agent features only read local files and Git history.

## What the app does

GitHub Command Center helps developers and repository maintainers complete common and advanced Git tasks without memorizing every command. A single local-first shell keeps the daily workflow on one screen while specialist tools stay one `Ctrl+K` away.

### Core capabilities

- Review working-tree changes, stage files or hunks, write commits, and inspect diffs.
- Browse commit history, compare refs, inspect objects, search revisions, and visualize the commit graph.
- Create, rename, compare, clean up, and safely delete branches and tags.
- Fetch, pull, push, prune, inspect remotes, and diagnose upstream configuration.
- Manage stashes and worktrees, including stash diff and conflict previews.
- Run interactive rebase, cherry-pick queues, bisect workflows, revert queues, and merge previews.
- Recover through reflog, dangling-object, detached-HEAD, lost-and-found, and reset recovery tools.
- Work with GitHub repository summaries and a personal repository portfolio, pull requests and issues with detail inspectors, PR checks and issue comments, a personal my-work inbox, read-only search, Actions runs with run/job detail, releases with notes/assets detail, security workflows, and repository readiness checks.
- Use developer tooling for code search, patch series, quality checks, build validation, Git objects, and revision explanation.
- Create release evidence, checksums, manifests, SBOM-ready outputs, and deterministic archives.

## New in v3.82

### Workspace Profile Health and Filtering

Workspace Profiles now include:

- Real-time filtering by profile name, repository path, branch, or note.
- A **Check health** action for one selected profile or all visible profiles.
- Statuses for `Ready`, `Missing`, `Not a Git repository`, and `Branch missing`.
- Read-only repository checks that do not change the working tree.

The v3.81 Workspace Profiles feature remains available for saving a friendly name, repository, preferred branch, and note, and for importing or exporting profiles as JSON.

## Requirements

- Python 3.10 or newer.
- Git installed and available on `PATH`.
- Tkinter, normally included with standard Windows Python installations. On macOS use the python.org installer, or Homebrew Python plus its Tk package (`brew install python-tk@3.12` for Python 3.12).
- A forge CLI only for forge features: `gh`, `glab`, `gt`/`tea`, `bkt`/`bb` or `az`. All Git and recovery tools work offline.

### Linux Tkinter packages

On Debian or Ubuntu:

```bash
sudo apt update
sudo apt install python3-tk git
```

On Fedora:

```bash
sudo dnf install python3-tkinter git
```

## Installation

### Option 1: Run from the release archive

1. Download `github_command_center_python_v3.125.0.zip`.
2. Verify its SHA-256 checksum against `github_command_center_python_v3.125.0.sha256`.
3. Extract the archive.
4. Open a terminal in the extracted folder.
5. Start the app:

```bash
python app.py
```

Windows users can also run:

```bat
run_windows.bat
```

Linux users can run:

```bash
chmod +x run_linux.sh
./run_linux.sh
```

### Option 2: Install with pipx (recommended for the CLI/TUI/MCP)

```bash
pipx install github-command-center
github-command-center   # desktop app
gccc status             # local-first CLI (same engine)
gccc-tui                # terminal dashboard
gccc-mcp                # local MCP server for agents
```

Package-manager manifests (winget, Scoop, Homebrew) are generated at release
time by `scripts/generate_package_manifests.py`; see `packaging/README.md`.

### Option 3: Install as a Python package

```bash
python -m pip install .
github-command-center
```

For contributors and validation tooling:

```bash
python -m pip install -e ".[dev]"
```

## Quick start

1. Start the application. On the first run, **Set up your workspace** asks which folder holds your projects, scans it for Git repositories in the background, and shows **Ready / Needs attention** cards. You can reopen it from Home or `Ctrl+K` → **Set up workspace**.
2. **Home** shows the single next action for the selected repository, six everyday quick actions, and a workspace portfolio with local branch, change, ahead/behind and optional forge status.
3. Click the repository selector in the top bar to switch repositories; you can also **Add folder…** or **Clone…** from a Git URL. Double-click a portfolio row to open that repository.
4. Open **Changes** to stage selected files, preview staged and worktree diffs, and commit in one screen. Your draft message survives refreshes until the commit actually succeeds.
5. Press `Ctrl+K` to search tools by name or intent, filter by category, and press `Ctrl+D` to favorite one. Favorites appear in the sidebar; `Ctrl+D` also works in the Tools view.
6. Use **Sync** to fetch, pull or push. Push asks for confirmation first, and remote URLs with embedded credentials are redacted in the UI.
7. Use **Workspaces** from the palette or Tools view to save and reopen repository + branch contexts.
8. Use **Fleet operations** from Home or `Ctrl+K` to plan status, fetch, pull, push, branch creation, commands or tracked-file searches across many repositories. Plans are dry-run by default.
9. Press `Ctrl+T` or use the **Theme** button in the top bar to cycle Light, Dark, Midnight and High contrast. The choice is saved locally, cached views repaint immediately, and specialist windows opened from the shell follow the active theme.

## Main navigation

The unified shell has seven views:

| View | Purpose |
|---|---|
| Home | First-run setup, today's next action, portfolio health and quick actions |
| Changes | Stage → preview → commit workflow |
| History | Commit list, search and detail inspector |
| Branches | Branch operations and links to worktrees/rebase |
| Sync | Remote state plus safe fetch, pull and push |
| Forge | Repository summary and portfolio, pull requests with detail/checks/files and issues with detail/checks/comments, my work, search, Actions runs with run/job detail, workflow definitions, Actions caches, releases with notes/assets detail and CI state from installed forge CLIs |
| Tools | Every specialist tool, grouped by category |

The left rail selects a destination and the content area shows matching tabs, so the current view is always obvious in both places. You can click either a rail item or a tab. Both paths refresh the selected view, but switching tabs no longer wipes text you are typing or a file selection. A background workspace scan also no longer rebuilds the Forge view, so loaded panels and typed input survive it. Specialist centers are opened from the palette or Tools view, so the navigation stays stable as features grow; repository-only tools now ask you to choose a repository instead of running Git in the app's own folder. The Forge view loads pull requests and issues on demand and shows provider errors with a **Retry** action, so switching views never waits on the network. Choose a loaded row and press **Open selected** (or double-click it) to open that item in your browser. The **My work** panel loads assigned and review-requested issues and pull requests only when you press **Load my work**. The **My repositories** panel lists the signed-in user's non-archived repositories only when you press **Load repositories**. The **Search** panel sends a query only when you press **Search** or press Enter in the query box; it can search issues, pull requests or repositories. The **Repository**, **My repositories**, **Actions runs**, **Releases**, **Workflow definitions**, **Actions caches**, **Pull request detail**, **Pull request files**, **Issue detail**, **Actions run detail** and **Release detail** panels also load only when you press their button; PR detail takes a number and shows the PR summary followed by its checks, reviews and comments, PR files shows the list of changed files, issue detail shows the issue summary followed by its comments, run detail shows a workflow run followed by its jobs, and release detail takes a tag and shows release notes followed by its assets. The Home portfolio also loads PR and CI status only when you click **Load forge status**; unloaded values are shown as "not loaded", never as zero. The classic 193-command palette remains available as **All classic commands**.

Set `GCC_LEGACY_UI=1` to open the previous GitHub-first shell.

### Forge providers

The Forge view uses a small provider contract instead of hardcoded GitHub calls:

- **GitHub** - `gh repo view` / `gh repo list` / `gh pr list` / `gh pr view` / `gh pr checks` / `gh pr diff` / `gh issue list` / `gh issue view` / `gh issue status` / `gh pr status` / `gh search issues|prs|repos` / `gh run list` / `gh run view` / `gh workflow list` / `gh cache list` / `gh release list` / `gh release view` for repository summary and portfolio, pull requests with detail/checks/files and issues with detail/checks/comments, my work, search, Actions runs with job detail, workflow definitions, Actions caches and releases with notes/assets detail.
- **GitLab** - `glab mr list` / `glab issue list` for merge requests and issues.
- **GitHub Enterprise Server** - `gh api --hostname` for self-hosted pull requests, issues and Actions.
- **Gitea / Forgejo / Codeberg** - `gt pr list` (with `gt --host`) or the legacy `tea pulls list`.
- **Azure DevOps** - `az repos pr list` with local organization/project/repository context.
- **Bitbucket Cloud / Data Center** - `bkt pr list` or `bb pr list`, with optional workspace/project context.
- **Third-party** - install a distribution that advertises a `gccc.providers` entry point. Providers implement `ForgeProvider`, `ToolProvider` or `AppLauncher` from `github_command_center.providers`; broken plugins are reported in the Forge view instead of stopping startup.

All built-in adapters return the same normalized review rows (number, title, state, author, URL), verified by a shared conformance suite. Forge queues are shown only for capabilities the connected provider reports, and **Open selected** only uses the URL returned by that local CLI call.

The Forge view's **Aggregated forge alerts** panel loads only when you press **Load alerts**. Providers with a `security` capability return dependency and code-scanning alerts; each forge is reported separately, so one CLI error or an unsupported forge cannot hide the others. GitHub reads open Dependabot and code-scanning alerts through `gh api`. No forge call happens while views render.

Providers with a `my_work` capability also offer **Load my work**. GitHub combines `gh issue status --json` and `gh pr status --json` into one read-only inbox of assigned, authored and review-requested items. The flattening happens in the adapter, no token is read by GCC, and a failed or unauthenticated CLI shows an error with **Retry** rather than an empty result.

Providers with a `search` capability also offer **Search**. GitHub uses `gh search issues --json`, `gh search prs --json` and `gh search repos --json` with a user-supplied query and a fixed scope chosen from a select box. The query is passed as one argv value after `--`, never through a shell; results are normalized and **Open selected** only uses URLs returned by that local CLI call.

The remaining read-only panels are capability-gated in the same way. **Load repository** uses `gh repo view --json` for the current repository's name, description, visibility and default branch. **Load repositories** uses `gh repo list --json --no-archived` for the signed-in user's repository portfolio, showing name, description, visibility and primary language. **Load actions** uses `gh run list --json` for recent workflow runs, **Load workflows** uses `gh workflow list --json` for workflow definitions (no URL is returned, so those rows have no browser link), **Load caches** uses `gh cache list --json` for Actions caches with a readable size (also link-free and read-only), and **Load releases** uses `gh release list --json` for published releases (the list command does not return URLs, so those rows have no browser link). **Load details** under **Pull request detail** takes a numeric PR number and combines `gh pr view --json` with `gh pr checks --json`: the first row is the PR summary and the following rows are its checks, then its reviews (author, state and collapsed comment, capped at 20) and conversation comments (author, timestamp and collapsed body, capped at 20). **Load files** under **Pull request files** takes a numeric PR number and uses `gh pr diff --name-only` to list changed files without patch text, capped at 200 entries. **Load details** under **Issue detail** takes a numeric issue number and uses `gh issue view --json`: the first row is the issue summary with its labels, and the following rows are its comments with author and timestamp. Comment bodies are collapsed to one line and capped at 240 characters so a long comment cannot flood the table. **Load details** under **Actions run detail** takes a run ID and uses `gh run view --json`: the first row is the workflow run with its conclusion, event and branch, followed by one row per job with its status. Only run and job metadata is requested; no log output is fetched. **Load details** under **Release detail** takes a release tag and uses `gh release view --json`: the first row is the release summary, the second is its notes, and the remaining rows are assets with type and download count. Asset rows carry no browser link, so selecting one never triggers a download. Every panel loads only on an explicit user request through the same background provider boundary, shows an error with **Retry** on CLI failure, and reads no token.

Use **Forge -> Configure connections** (or `Ctrl+K`, "Configure forge connections") to set a self-hosted hostname or Azure project. GCC stores only non-secret host/project values in `~/.gccc-providers.json`; tokens stay in the CLI's own credential store. Sign in with `gh auth login`, `glab auth login`, `gt login` / `tea login add`, `bkt auth login` / your `bb` login command or `az login`. No sign-in or network call happens automatically.

### Fleet operations

Open **Home -> Fleet operations** or press `Ctrl+K` and search "Fleet operations". Choose repositories with `Space`, pick an action, then press **Plan** to see a dry-run table before anything changes. **Run** asks for confirmation and produces the same table with real Git output.

Fleet operations cover status, fetch, pull (fast-forward only), push, create branch, run command and search code. Dirty worktrees, divergent branches, missing upstreams and unpublished branches are skipped with a visible reason; no mutating Git command runs for those rows. **Run command** uses an argument list with no implicit shell, so quote only when the target command needs it. **Search code** uses `git grep` on tracked files. Reports can be exported as JSON. Fleet work runs on a background thread, so navigation and typing stay responsive, and it does not use forge credentials.

Save the current action as a named recipe, then load it again from the **Recipe** list. Non-secret recipes are stored in `~/.gccc-fleet-recipes.json`. **Export YAML** writes a GitHub Actions starting point that you should review before committing it to a repository.

### Workspace groups

Open **Home -> Workspace groups** or press `Ctrl+K` and search "Workspace groups". A group gives a project, customer or shift a name, tags and a note. Add one or more roots; discovery scans nested folders for Git repositories. Add explicit repositories only when they live outside those roots. Embedded repositories under a root are collapsed automatically.

**Use current workspace** copies your existing roots and repository into the editor. **Use group** applies the saved paths to the workspace and scans them in the background. **Choose folder** and **Add current repo** help build a group without typing long paths.

Groups are local and non-secret. **Export** writes JSON next to the file you choose; paths under that folder are stored relative to it, so you can commit the file in the repository that owns the workspace. **Import** merges groups by name and never deletes unrelated local groups. Existing workspace profiles remain available under the separate **Workspace profiles** command.

### Task workspaces

Open **Home -> Task workspace** or press `Ctrl+K` and search "Task workspaces". Enter a task name, choose a parent folder and select repositories. **Plan** runs locally in the background and shows one row per repository: safe worktrees are planned, while dirty, divergent or conflicting worktrees are skipped with a reason. The branch defaults to `task/<task-name>` from the current commit; you can change the prefix or starting point.

**Create** asks for confirmation, creates only the planned local worktrees, and writes a `.code-workspace` file next to them with relative folder paths. The default parent folder is `~/gccc-task-workspaces`. No network or forge credential is used. **Export JSON** saves the reviewed plan or the creation report. Duplicate repository names get unique worktree folder names.

### Agent readiness

Open **Home -> Agent readiness** or press `Ctrl+K` and search "Agent readiness". Press **Scan** to inspect the portfolio for agent instruction files: `AGENTS.md`, `CLAUDE.md`, `.claude/`, `.github/copilot-instructions.md`, `.cursorrules`, `.cursor/rules/`, `aider.conf.yml`, `.aider.conf.yml`, `GEMINI.md` and `.windsurfrules`. Repositories with at least one match are marked agent-enabled, with the detecting agents and config paths shown in the results table. **Export JSON** saves the scan. Detection is read-only, local-only, does not run Git and never calls a forge.

### Agent attribution

Open **Home -> Agent attribution** or press `Ctrl+K` and search "Agent attribution". Press **Analyze** to read the last 200 commits per repository (configurable) and report the agent-authored share from local trailers such as `Co-authored-by:` and `Generated-by:`, or from known bot authors such as Dependabot. The table shows agent commits, percentage, detected agents, distinct files touched and the most recent agent commit; selecting a row shows sample subjects. **Export JSON** saves the report. Analysis is read-only, runs on a background thread and never contacts a forge.

### Agent prompt library

Open **Home -> Agent prompts** or press `Ctrl+K` and search "Agent prompt library". Save named prompt recipes with tags and an optional repository scope, then render them with `{{repo}}`, `{{branch}}`, `{{task}}` and `{{name}}` placeholders. **Preview** shows the rendered prompt and a suggested argv command for Claude, Copilot, Codex, Gemini, Aider or Cursor; **Copy prompt** and **Copy command** put them on the clipboard. **Import** merges shared JSON by name and scope. Prompts are stored in `~/.gccc-agent-prompts.json` as non-secret context. GCC never launches an agent from this window and stores no credentials.

### Agent sessions

Open **Home -> Agent sessions** or press `Ctrl+K` and search "Agent sessions". Press **Scan logs** to read recent local session files from Claude Code, Codex, Copilot, Gemini CLI and Aider, or from log folders you add with **Add folder...**. Results show the agent, session id, matching repository, last file activity, event count and the first prompt or message; selecting a row shows the last excerpt with obvious secrets masked. **Export JSON** saves the report. This is local file activity, not live process status: GCC does not inspect processes, run Git, launch an agent or call a forge. Added folders are stored as non-secret preferences.

### Local MCP server

Run `gccc-mcp` (or `github-command-center mcp`) to serve GCC tools over stdio using newline-delimited JSON-RPC. Eleven read-only tools are always available: repository discovery and status, recent commits, fleet status, tracked-file grep and dry-run plans, task-workspace plans, agent readiness, attribution and sessions, and the prompt list. Every tool stays on this machine: arguments are passed as argv to Git, no shell is implied, and no forge call is made.

Mutating tools are not registered by default. Start with `--allow-writes` to expose `gccc_fleet_apply` and `gccc_task_workspace_create`; each call still returns an approval token that a human must review and repeat with `approval_token`. Tokens are bound to the exact arguments, single-use and expire after five minutes. Repeat `--root FOLDER` to override the workspace roots from preferences. There is no account, telemetry or network listener.

Example MCP client configuration:

```json
{
  "mcpServers": {
    "gccc": {
      "command": "gccc-mcp",
      "args": ["--root", "C:/src"]
    }
  }
}
```

Every tool call is appended to a local JSON Lines audit file (`~/.gccc-mcp-audit.jsonl` by default; override with `--audit-log`). Open **Home -> MCP activity** or press `Ctrl+K` and search "MCP activity" to review the client name, tool, outcome, approval decision, duration and sanitized arguments. Approval tokens are never written, obvious secrets are masked and the log is bounded. **Refresh**, **Export JSON** and **Clear log...** are local-only actions; the viewer never starts the server or changes a repository. This is a human-review trail on your machine, not telemetry.

### Local CLI

The `gccc` command (also available as `github-command-center <command>`) is a headless companion to the desktop shell. It calls the same local services and duplicates no Git logic. The name `gccc` avoids a collision with the system `gcc` compiler.

```bash
gccc status                         # local Git state across workspace roots
gccc where                          # configured roots and discovered repositories
gccc doctor                         # local-only health checks
gccc grep "TODO"                    # search tracked files in every repository
gccc sync fetch                     # dry-run a safe fleet sync; nothing changes
gccc sync fetch --apply             # explicit human decision to contact remotes
gccc task "ship CLI" --task-root C:/worktrees
gccc task "ship CLI" --task-root C:/worktrees --apply
gccc agents scan                    # local agent instruction files
gccc agents attribute               # agent-authored commits from local Git history
gccc agents sessions                # recent local agent session files
gccc prompts list --task "ship CLI" # render prompts and argv previews only
gccc plugins list                   # browse the offline plugin catalog
gccc plugins verify com.githubcc.git-status
gccc plugins trust --publisher "Example Labs" --key C:/keys/publisher.key  # dry run
gccc plugins trust --publisher "Example Labs" --key C:/keys/publisher.key --apply
gccc plugins verify com.githubcc.git-status --key C:/keys/publisher.key --package C:/packages/plugin.zip
gccc plugins install com.githubcc.git-status --target C:/src/demo
gccc plugins install com.githubcc.git-status --target C:/src/demo --apply
gccc plugins install com.githubcc.git-status --target C:/src/demo --apply --replace
gccc plugins install com.githubcc.git-status --target C:/src/demo --key C:/keys/publisher.key --package C:/packages/plugin.zip --apply
gccc editor vscode --target C:/src/demo         # plan local editor tasks
gccc editor vscode --target C:/src/demo --apply # write the reviewed tasks file
gccc editor cursor --target C:/src/demo         # Cursor reads the same tasks file
gccc editor jetbrains --target C:/src/demo      # plan JetBrains run configurations
gccc editor jetbrains --target C:/src/demo --apply
gccc audit                          # review the local MCP tool-call log
```

Add `--json` to any command for machine-readable output, and repeat `--root FOLDER` to override the roots stored in preferences. All commands work without an account or forge CLI. `sync --apply` is the only path that can contact a Git remote; it still skips dirty, divergent and unavailable worktrees. `task`, `plugins install`, `editor` and `plugins trust` are dry-run until `--apply`. No CLI command launches an agent, opens a forge, downloads a plugin or sends telemetry.

### Terminal dashboard

Run `gccc-tui` (or `gccc tui`) for a portable, stdlib-only dashboard over the same reports. It works in any terminal on Windows, Linux and macOS; `curses` and third-party packages are not required. Every panel appears only after you enter a command, and the active panel is marked in the top rail.

```text
overview | repos | where | doctor   Read-only portfolio views
grep TEXT                           Search tracked files
sync fetch|pull|push                Dry-run a safe fleet plan
task NAME --root FOLDER             Dry-run task worktrees
agents scan|attribute|sessions      Local agent reports
plugins [QUERY]                     Browse the offline plugin catalog
editor vscode|cursor|jetbrains --target REPO  Plan local editor tasks
prompts [TASK]                      Render prompt previews only
audit                               Review the local MCP tool log
apply                               Run the reviewed plan after confirmation
refresh | quit                      Reload this panel / leave
```

Numbers `1`-`9` are shortcuts for most panels; `plugins` and `editor` are typed by name. `sync`, `task` and `editor` always show a dry run first; `apply` refuses to run without a reviewed plan and asks you to type `yes`. Only an applied `sync` plan can contact a Git remote. The dashboard never opens a forge, launches an agent, reads credentials or sends telemetry. Use `--preferences FILE`, `--root FOLDER` (repeatable), `--prompts-file FILE`, `--audit-log FILE` and `--no-color` to control its local inputs.

### Offline plugin catalog

`gccc plugins` is the local foundation for a future marketplace. It discovers three kinds of manifests without a network call:

- three bundled reference plugins (`com.githubcc.git-status`, `com.githubcc.pytest-quick`, `com.githubcc.forge-pr-list`);
- an optional user catalog at `~/.gccc-plugin-catalog.json` (or `--catalog FILE`), containing a `plugins` array of manifest-version-1 objects;
- project manifests already stored under `<repo>/.git/gccc-plugins/*.json` in configured workspace roots.

Every entry is assessed with the same allowlist, permission and trust rules as the desktop Plugin Manager. Trusted publishers and signature policy come only from `~/.gccc-plugin-trust.json`; nothing is trusted automatically. `plugins list --query TEXT`, `--allowed-only`, `plugins verify ID` and `plugins install ID --target REPO` are read-only or dry-run by default. `plugins install ... --apply` copies the reviewed JSON into the target repository's `.git/gccc-plugins` folder; it never executes the plugin command. If a manifest is already installed, the plan is blocked until you review it and pass `--replace`.

#### Offline publisher verification

`gccc plugins trust --publisher NAME --key FILE` pins a publisher by the **SHA-256 fingerprint** of a verification key you already own. GCC writes only that fingerprint to `~/.gccc-plugin-keys.json` (or `--keys-file FILE`); the key bytes are read for the single operation and never stored. `plugins trust --list`, `--publisher NAME --remove` and `--apply` follow the same dry-run-then-confirm rule as other mutations.

`gccc plugins verify ID --key FILE [--package FILE]` checks the manifest's HMAC signature against the pinned publisher fingerprint and, when supplied, checks a local package file against the manifest's declared SHA-256. Results are `verified`, `unverified` or `invalid`; an `invalid` verification blocks installation even if `--apply` is used. `plugins install` accepts the same `--key`, `--package` and `--keys-file` flags, so a signature-required policy can be satisfied in the same local invocation without storing key material. No key, package or catalog is downloaded from anywhere. When the trust policy requires signatures, an entry is blocked unless it verifies successfully.

### Editor task adapters

`gccc editor vscode --target REPO` (or `gccc editor cursor --target REPO`) plans a set of VS Code-compatible tasks in `<repo>/.vscode/tasks.json`. Each task uses the `process` type with an argv-only `gccc` command for a read-only or dry-run report: status, where, doctor, agent scan, plugin list, audit and a **dry-run** fetch plan. No task applies a plan, contacts a remote, opens a forge or launches an agent.

Existing configuration is preserved: the plan merges the GCC tasks into the current JSON object, keeps your `inputs`, settings and custom tasks, and refuses to replace a `GCC:` label whose command differs. If `tasks.json` contains JSONC comments, trailing commas or unquoted keys, the adapter blocks the write instead of corrupting the file — move it aside, convert it to strict JSON and retry. Nothing changes until you review the dry run and rerun with `--apply`; the write is atomic. Cursor is a VS Code fork and reads the same tasks file, so both adapter names are discoverable without a second format.

`gccc editor jetbrains --target REPO` writes one Shell Script run configuration per task under `<repo>/.idea/runConfigurations/`. Each configuration runs `gccc` with the same fixed, simple argument tokens from the shared task set, uses `$PROJECT_DIR$` as the working directory, and has no before-launch hook or automatic execution. JetBrains uses a command string rather than an argv array, so the adapter refuses any token that is not a simple safe token; no path, shell metacharacter or user text is interpolated. Existing XML files are never overwritten: identical GCC configurations are left alone, and differing or malformed files are reported as warnings and preserved. Only missing files are written after review and `--apply`.

## Workspace Profiles help

The unified shell now has a **★ Profiles** menu in the top bar. Use it to save the current repository + branch, switch instantly to a saved profile, or open the full manager. Profiles stay local and only a profile you choose can switch branches.

- Select **Workspaces** in the Local Git header.
- Choose **Save current** to store the current repository and branch.
- Add an optional note such as `release workspace` or `customer hotfix`.
- Use the filter box to narrow profiles.
- Select a profile and choose **Check health**, or clear the selection to check all visible profiles.
- Double-click a profile or choose **Open** to open the repository and switch to its preferred branch. The quick menu and full manager use the same safety plan: missing or non-Git repositories are blocked, and a missing branch asks before opening the repository without switching.
- Use **Export** and **Import** to back up or move profiles. Import asks **Yes** to replace everything, **No** to merge safely with existing profiles, or **Cancel** to stop. Merge keeps unrelated profiles and updates only matching names; replacing requires explicit confirmation.
- Changes made in the full manager refresh the shell's **★ Profiles** menu as soon as the manager closes. Both surfaces now share the same local profile file when the manager is opened from the unified shell.

Profiles are stored at:

```text
~/.github_command_center/workspace_profiles.json
```

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+K` | Open command palette |
| `Ctrl+1` … `Ctrl+7` | Switch views |
| `F5` | Refresh the current view and repository list |
| `Ctrl+D` | Favorite the selected tool in the palette or Tools view |
| `Ctrl+T` | Cycle Light → Dark → Midnight → High contrast theme |
| `↑` / `↓` in repository picker | Move through discovered repositories without leaving the search box |
| `Tab` / `Shift+Tab` | Move keyboard focus |
| `Enter` / `Space` | Activate the focused control |

Appearance (Light, Dark, Midnight or High contrast), the last repository, workspace roots, setup completion, favorites and recent commands are stored in `~/.gccc-preferences.json`. The portfolio snapshot is cached locally in `~/.gccc-portfolio.json`; forge columns stay empty until you ask for a refresh. Non-secret forge connection context is stored in `~/.gccc-providers.json`, named workspace groups in `~/.gccc-workspace-groups.json`, agent prompt recipes in `~/.gccc-agent-prompts.json`, and custom agent log folders in `agent_log_roots` inside `~/.gccc-preferences.json`.

## Safety and security

- No `shell=True` command execution.
- Feature domains cannot invoke subprocesses directly and must use the process gateway.
- Zero bare exception handlers and zero direct broad `except Exception` handlers.
- Destructive operations use confirmations, previews, policies, or recovery guidance where appropriate.
- Plugin trust and plugin-security checks are included.
- CI includes Ruff, Bandit, pip-audit, CodeQL, dependency review, test, architecture, coverage, and packaging gates.
- Release archives include deterministic packaging, SHA-256 checksums, file manifests, and integrity validation.

## Architecture

The application uses a focused UI shell, bounded feature domains, compatibility facades, services, and centralized command/process gateways.

```text
UI shell
  -> centers and bounded feature domains
      -> services and policy boundaries
          -> Git command gateway / process gateway / forge adapters
```

Architecture limits are enforced automatically for shell size, domain size, class count, facade size, subprocess boundaries, and unsafe shell execution.

See `ARCHITECTURE.md` for details.

## Configuration and local data

User preferences and Workspace Profiles are stored under:

```text
~/.github_command_center/
```

The application does not store repository contents in this folder. Export important workspace profiles and groups before replacing or resetting your user configuration.

## Troubleshooting

### Git is not found

Confirm:

```bash
git --version
```

If this fails, install Git and restart the terminal or application.

### Tkinter is missing

On Linux, install the platform Tkinter package. On Windows, rerun the official Python installer and enable Tcl/Tk support.

### A saved workspace is missing

Open **Workspaces**, select the profile, and run **Check health**. If the folder moved, delete the old profile and save the repository again from its new path.

### A preferred branch cannot be opened

The repository still opens, but the app shows a warning. Verify that the branch exists locally, fetch the repository, or update the saved profile.

### GitHub features are unavailable

Verify network access and the relevant GitHub authentication or GitHub CLI setup. Local Git functionality remains available independently.

## Validation and release gates

Run the standard local validation:

```bash
python -m compileall -q .
python -m pytest -q
python scripts/architecture_gate.py
python scripts/security_gate.py
python scripts/release_readiness_gate.py
python scripts/packaging_gate.py
```

CI additionally runs supported Python/OS matrices, coverage, Ruff, Bandit, pip-audit, CodeQL, dependency review, package build, clean installation, SBOM generation, and artifact attestation.

## Development

```bash
git clone <repository-url>
cd <repository-folder>
python -m venv .venv
```

Activate the environment and install development dependencies:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

When adding a feature:

- Keep UI code in a center or bounded feature domain.
- Put reusable logic in a service.
- Route Git and external commands through the approved gateways.
- Add tests and update README, changelog, release notes, and user guidance.
- Run every release gate before packaging.

## Project documentation

- `docs/USER_GUIDE.md`: user workflows and operating guidance.
- `ARCHITECTURE.md`: application structure and boundaries.
- `SECURITY.md`: vulnerability reporting and security practices.
- `ACCESSIBILITY.md`: keyboard and accessibility design rules.
- `CONTRIBUTING.md`: contributor expectations.
- `CHANGELOG.md`: cumulative release history.
- `RELEASE_NOTES.md`: current release details.
- `ROADMAP.md`: planned product direction.
- `PLUGIN_SECURITY.md`: plugin trust and validation controls.
- `WINDOWS_VALIDATION.md`: Windows-specific validation.

## Contributing

Contributions should include tests, documentation updates, and successful architecture, security, readiness, and packaging gates. See `CONTRIBUTING.md` for the complete process.

## Community and contributing

See `CONTRIBUTING.md` for the development setup and quality gates, and
`CODE_OF_CONDUCT.md` for community standards. Good first contributions:
run the CLI/TUI smoke checks on a new OS, report packaging issues with the
bug template, or add a recorded-fixture conformance test for a forge adapter.
Please open an issue before large changes so scope can be agreed.

## Security reporting

Do not disclose suspected vulnerabilities publicly before maintainers can assess them. Follow the process in `SECURITY.md`.

## License

MIT — see [`LICENSE`](LICENSE). The authoritative version is the single `__version__` value in `github_command_center/__init__.py`; packaging and gates derive from it.

## Release

Current version: **3.125.0** — Artifact: `github_command_center_python_v3.125.0.zip`

## Cumulative release lineage

- **v3.71.0** added Ref Compare, Revision Explain, Git log visualization, stash workbench, and worktree workbench capabilities.
- **v3.72.0** added interactive commit graph filters plus stash diff and conflict previews.
- Later releases retained these features while improving architecture, error handling, CI/security, packaging, release evidence, process boundaries, and Workspace Profiles.
