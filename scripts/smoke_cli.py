"""Release smoke for the local-first CLI (recreated after temp cleanup)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
PY = sys.executable
SECRET = "ghp_SMOKE1234567890abcdefghijklmnopqrstuv"
EXPECTED_VERSION = (
    (PROJECT / "github_command_center" / "__init__.py").read_text(encoding="utf-8").split('"')[1]
)


def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def main() -> int:
    checks: dict[str, bool] = {}
    failures: list[str] = []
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
        prompts = tmp / "prompts.json"
        prompts.write_text(
            json.dumps({
                "prompts": [{
                    "name": "smoke",
                    "prompt": "inspect {{repo}}",
                    "agent": "generic",
                }]
            }),
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(PROJECT) + os.pathsep + env.get("PYTHONPATH", "")
        flags = ["--preferences", str(prefs), "--root", str(tmp)]

        def run(args: list[str]) -> subprocess.CompletedProcess:
            return subprocess.run(
                [PY, "-m", "github_command_center.cli", *args],
                cwd=tmp,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

        def check(name: str, args: list[str], *, expect: int = 0) -> tuple:
            result = run(args)
            ok = result.returncode == expect
            payload = None
            if "--json" in args and result.stdout.strip():
                try:
                    payload = json.loads(result.stdout)
                except json.JSONDecodeError:
                    ok = False
            checks[name] = ok
            if not ok:
                failures.append(
                    f"{name}: rc={result.returncode} err={result.stderr[-400:]}"
                )
            return result, payload

        version = run(["--version"])
        checks["version"] = version.stdout.strip() == EXPECTED_VERSION
        check("status", ["status", *flags, "--json"])
        check("where", ["where", *flags, "--json"])
        check("doctor", ["doctor", *flags, "--json"])
        check("grep", ["grep", "needle", *flags, "--json"])
        check("sync_dry_run", ["sync", "fetch", *flags, "--json"])
        check("task_dry_run", ["task", "smoke task", *flags, "--task-root", str(tmp / "tasks"), "--json"])
        check("agents_scan", ["agents", "scan", *flags, "--json"])
        check("agents_attribute", ["agents", "attribute", *flags, "--json"])
        check("agents_sessions", ["agents", "sessions", *flags, "--json"])
        check("plugins", ["plugins", "list", *flags, "--json"])
        check("prompts", ["prompts", "list", *flags, "--json", "--prompts-file", str(prompts)])
        check("editor_plan", ["editor", "vscode", *flags, "--target", str(repo), "--json"])
        check("editor_apply", ["editor", "vscode", *flags, "--target", str(repo), "--json", "--apply"])
        checks["editor_file"] = (repo / ".vscode" / "tasks.json").is_file()
        check("editor_jetbrains_plan", ["editor", "jetbrains", *flags, "--target", str(repo), "--json"])
        check(
            "editor_jetbrains_apply",
            ["editor", "jetbrains", *flags, "--target", str(repo), "--json", "--apply"],
        )

        # Write the audit line through the real service so masking is exercised.
        sys.path.insert(0, str(PROJECT))
        from github_command_center.services.mcp_audit_service import McpAuditService

        McpAuditService(audit).append({
            "timestamp": "2026-01-01T00:00:00Z",
            "tool": "git_status",
            "client": "smoke",
            "outcome": "ok",
            "approval": "not_required",
            "duration_ms": 3,
            "arguments": {"token": SECRET, "path": str(repo)},
        })
        result, _ = check("audit", ["audit", *flags, "--json", "--audit-log", str(audit)])
        stored = audit.read_text(encoding="utf-8")
        checks["audit_masked"] = (
            SECRET not in result.stdout
            and SECRET not in stored
            and "[redacted]" in stored
        )

        checks["no_errors"] = all(checks.values())
    print(json.dumps({"checks": checks, "version": EXPECTED_VERSION}, indent=2))
    if failures:
        print("\n".join(failures), file=sys.stderr)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
