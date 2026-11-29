
# Extensibility Guide

## Built-in centers
Advanced GUI tools are independent `tk.Toplevel` centers registered in `CommandPalette.commands` with display name, callable and search keywords.

## JSON command plugins
Plugin files live under `.git/gccc-plugins/*.json` and use this schema:

```json
{
  "name": "Run project tests",
  "description": "Local test command",
  "command": ["python", "-m", "pytest", "-q"],
  "enabled": true
}
```

Commands are executed directly as argument arrays with the repository as working directory. Shell strings are not evaluated. Users must still review plugins because they execute with the current user's permissions.

## Offline plugin catalog

`gccc plugins list|verify|install` reads manifest-version-1 plugins from the bundled reference set, `~/.gccc-plugin-catalog.json` (or `--catalog FILE`) and `<repo>/.git/gccc-plugins/*.json` under configured workspace roots. Each entry is assessed by `PluginSecurityService` against the executable allowlist, declared permissions and the explicit publisher trust store at `~/.gccc-plugin-trust.json`. The catalog never downloads, executes, signs or auto-trusts a plugin.

```bash
gccc plugins list --query forge --json
gccc plugins verify com.githubcc.git-status
gccc plugins install com.githubcc.git-status --target C:/src/demo
gccc plugins install com.githubcc.git-status --target C:/src/demo --apply
```

`install` is dry-run by default. With `--apply` it copies only the reviewed manifest JSON into the target repository's `.git/gccc-plugins` folder, where the existing Plugin Manager can enable or run it. Blocked manifests are refused even with `--apply`.

## Editor task adapters

`gccc editor vscode|cursor --target REPO` generates VS Code-compatible tasks in `<repo>/.vscode/tasks.json`. The task set is defined in `EditorAdapterService.GCC_TASKS` and maps one-to-one to shared CLI reports. Every task uses `type: "process"` with an argv list (`gccc`, subcommand, arguments); no shell string is evaluated and no `--apply` flag is generated. The only remote-shaped task is `sync fetch`, which stays a dry run.

```bash
gccc editor vscode --target C:/src/demo          # review the plan
gccc editor vscode --target C:/src/demo --apply  # atomic, reviewed write
```

The merge rules are deliberately conservative:

- the target must be an existing directory containing `.git`;
- an existing `tasks.json` must parse as **strict JSON** into an object with an array `tasks` key; JSONC comments, trailing commas and unquoted keys are refused, never rewritten;
- existing keys (including `inputs` and custom tasks) are preserved; only missing `GCC:` labels are added;
- a `GCC:` label whose command differs from the canonical task is kept and reported as a warning, so user edits are never silently overwritten;
- when every task is already present, the action is `unchanged` and `apply` does not touch the file.

Cursor is a VS Code fork and reads the same `.vscode/tasks.json`, so the two adapter names share a format without inventing a second one. The service only reads and writes files: it has no subprocess, network, forge or agent-launch surface.

## Engineering rules
1. Confirm destructive actions.
2. Never display stored secrets.
3. Prefer FF-only pull and normal branch deletion.
4. Keep private state under `.git/gccc-*`.
5. Keep shared controls in tracked project files.
6. Capture command output and exit code.
7. Preserve prior features and cumulative documentation.
8. Add new built-in centers to Command Palette with useful keywords.

## v3.1 platform services
New centers demonstrate reusable patterns for threaded subprocess jobs, user-level JSON preferences, standard-library SQLite persistence and built-in smoke testing. Future modular centers should reuse these patterns when the large GUI module is split into a `centers/` package.

## v3.3 patch and recovery patterns
PartialStagingCenter uses Git-produced patch headers and applies selected hunks through temporary files with `git apply --cached`. ReflogRecoveryCenter treats branch creation as the default recovery action and keeps reflog expiration dry-run only. Future recovery tools should preserve these non-destructive defaults.

## v3.4 history tooling
InteractiveRebaseEditor writes an explicit todo plan through a temporary GIT_SEQUENCE_EDITOR and creates a safety branch first. UnifiedRefBrowser uses `for-each-ref`. RepositoryHistoryBrowser uses `ls-tree` and `show` so browsing does not mutate the working tree.

