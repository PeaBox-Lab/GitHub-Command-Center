"""Release smoke for the portable terminal dashboard."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
SECRET = "ghp_TUISMOKE1234567890abcdefghijklmnopqrs"
sys.path.insert(0, str(PROJECT))

from github_command_center.services.mcp_audit_service import McpAuditService  # noqa: E402
from github_command_center.tui import Dashboard  # noqa: E402


def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def main() -> int:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        repo = tmp / "repo"
        repo.mkdir()
        git("init", "-q", cwd=repo)
        git("config", "user.email", "smoke@example.invalid", cwd=repo)
        git("config", "user.name", "Smoke", cwd=repo)
        (repo / "README.md").write_text("needle in a haystack\n", encoding="utf-8")
        git("add", ".", cwd=repo)
        git("commit", "-qm", "init", cwd=repo)
        (tmp / "tasks").mkdir()

        prefs = tmp / "prefs.json"
        audit = tmp / "audit.jsonl"
        McpAuditService(audit).append({
            "timestamp": "2026-01-01T00:00:00Z",
            "tool": "git_status",
            "client": "smoke",
            "outcome": "ok",
            "approval": "not_required",
            "duration_ms": 3,
            "arguments": {"token": SECRET, "path": str(repo)},
        })
        commands = [
            "help",
            "where",
            "doctor",
            "grep needle",
            "agents scan",
            "plugins",
            "prompts",
            "audit",
            "apply",
            f"editor vscode --target {repo}",
            "apply",
            f"editor jetbrains --target {repo}",
            "apply",
            "sync fetch",
            "apply",
            f"task demo --root {tmp / 'tasks'}",
            "apply",
            "quit",
        ]
        answers = ["yes", "no", "no", "no"]
        output: list[str] = []
        index = 0

        def reader(_prompt: str) -> str:
            nonlocal index
            if index >= len(commands):
                raise EOFError
            line = commands[index]
            index += 1
            return line

        def confirm(prompt: str) -> str:
            output.append(prompt)
            return answers.pop(0) if answers else "no"

        dashboard = Dashboard(
            preferences=str(prefs),
            roots=[str(tmp)],
            audit_log=str(audit),
            reader=reader,
            writer=output.append,
            confirm=confirm,
            color=False,
            width=120,
        )
        code = dashboard.run()
        text = "\n".join(output)
        checks["exit_code"] = code == 0
        checks["active_marker"] = "[repositories]" in text
        checks["help"] = "Commands (all local" in text
        checks["doctor"] = "Doctor" in text
        checks["grep"] = "needle in a haystack" in text
        checks["agents"] = "Agents - scan" in text
        checks["plugins"] = "Plugin catalog" in text
        checks["prompts"] = "Prompt previews" in text
        checks["audit"] = "MCP activity" in text
        stored = audit.read_text(encoding="utf-8")
        checks["masked_secret"] = (
            SECRET not in text and SECRET not in stored and "[redacted]" in stored
        )
        checks["no_plan_gate"] = "No reviewed plan" in text
        checks["editor"] = (repo / ".vscode" / "tasks.json").is_file()
        checks["editor_cancelled"] = not (repo / ".idea").exists()
        checks["sync_dry_run"] = "sync fetch [DRY RUN]" in text
        checks["sync_cancelled"] = "Cancelled sync fetch" in text
        checks["task_dry_run"] = "task demo [DRY RUN]" in text
        checks["task_cancelled"] = "Cancelled task demo" in text
        checks["no_traceback"] = "Traceback" not in text
    print(json.dumps({"checks": checks}, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
