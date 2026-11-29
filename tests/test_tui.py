"""Portable terminal dashboard: shared reports, explicit plans, safe applies."""

from __future__ import annotations

import ast
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from github_command_center import cli, tui


ROOT = Path(__file__).parents[1]


def _fake_report(calls: list, *, error: OSError | None = None):
    def build(args):
        calls.append(args)
        if error is not None:
            raise error
        return {"summary": f"{args.command} ok", "ok": True}, [f"{args.command} local report line"], 0

    return build


def _dashboard(monkeypatch, *, confirm=lambda _prompt: "no", writer=None, reader=None):
    calls: list = []
    monkeypatch.setattr(tui, "build_report", _fake_report(calls))
    written = writer if writer is not None else []
    dashboard = tui.Dashboard(
        reader=reader or (lambda _prompt: ""),
        writer=written.append,
        confirm=confirm,
        width=100,
    )
    return dashboard, calls, written


def test_parser_and_entry_point_expose_terminal_dashboard():
    args = tui.build_parser().parse_args(
        ["--root", "C:/src", "--prompts-file", "C:/prompts.json", "--audit-log", "C:/audit.jsonl", "--no-color"]
    )
    assert args.roots == ["C:/src"]
    assert args.prompts_file == "C:/prompts.json"
    assert args.audit_log == "C:/audit.jsonl"
    assert args.no_color is True
    assert cli.build_parser().parse_args(["tui"]).command == "tui"
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert metadata["project"]["scripts"]["gccc-tui"] == "github_command_center.tui:main"


def test_active_panel_is_visible_and_reports_are_not_built_during_render(monkeypatch):
    dashboard, calls, written = _dashboard(monkeypatch)

    assert dashboard.handle("overview") is True
    assert [args.command for args in calls] == ["status", "doctor"]
    assert written == []

    dashboard.renderer.render(dashboard.state)
    output = "\n".join(written)
    assert "[overview]" in output
    assert "Status: Overview loaded" in output
    assert "Doctor: doctor ok" in output
    assert len(calls) == 2


def test_panels_reuse_cli_reports_without_new_logic(monkeypatch):
    dashboard, calls, _written = _dashboard(monkeypatch)
    commands = {
        "repos": "status",
        "where": "where",
        "doctor": "doctor",
        "grep needle": "grep",
        "agents scan": "agents",
        "agents attribute": "agents",
        "agents sessions": "agents",
        "plugins forge": "plugins",
        "editor vscode --target C:/src/demo": "editor",
        "editor jetbrains --target C:/src/demo": "editor",
        "prompts ship": "prompts",
        "audit": "audit",
    }
    for command, expected in commands.items():
        calls.clear()
        assert dashboard.handle(command) is True
        assert [args.command for args in calls] == [expected]

    dashboard.handle("agents sessions")
    assert calls[-1].agent_command == "sessions"
    dashboard.handle("plugins forge")
    assert calls[-1].plugin_query == "forge"
    dashboard.handle("editor cursor --target C:/src/demo")
    assert calls[-1].editor_command == "cursor" and calls[-1].editor_target == "C:/src/demo"
    dashboard.handle("grep needle")
    assert calls[-1].pattern == "needle"
    dashboard.handle("prompts ship")
    assert calls[-1].task == "ship"


def test_sync_plan_is_dry_run_and_apply_needs_confirmation(monkeypatch):
    dashboard, calls, _written = _dashboard(monkeypatch, confirm=lambda _prompt: "yes")

    assert dashboard.handle("sync pull") is True
    assert calls[-1].command == "sync"
    assert calls[-1].operation == "pull"
    assert calls[-1].apply is False
    assert dashboard.state.pending.label == "sync pull"

    assert dashboard.handle("apply") is True
    assert calls[-1].apply is True
    assert dashboard.state.pending is None
    assert "Applied reviewed plan" in dashboard.state.status


def test_apply_is_refused_without_a_plan_and_after_a_cancelled_confirmation(monkeypatch):
    calls: list = []
    monkeypatch.setattr(tui, "build_report", _fake_report(calls))
    dashboard = tui.Dashboard(writer=lambda _text: None, confirm=lambda _prompt: "no")

    assert dashboard.handle("apply") is True
    assert calls == []
    assert "No reviewed plan" in dashboard.state.status

    assert dashboard.handle("sync fetch") is True
    assert dashboard.handle("apply") is True
    assert [args.apply for args in calls] == [False]
    assert "Cancelled sync fetch" in dashboard.state.status
    assert dashboard.state.pending is not None


def test_task_requires_a_root_then_plans_before_apply(monkeypatch):
    dashboard, calls, _written = _dashboard(monkeypatch, confirm=lambda _prompt: "yes")

    assert dashboard.handle("task ship") is True
    assert calls == []
    assert "Usage: task" in dashboard.state.status

    assert dashboard.handle("task ship --root C:/worktrees") is True
    assert calls[-1].command == "task"
    assert calls[-1].name == "ship"
    assert calls[-1].task_root == "C:/worktrees"
    assert calls[-1].apply is False

    assert dashboard.handle("apply") is True
    assert calls[-1].apply is True


def test_editor_panel_plans_then_applies_only_after_confirmation(monkeypatch):
    dashboard, calls, _written = _dashboard(monkeypatch, confirm=lambda _prompt: "yes")

    assert dashboard.handle("editor notepad --target C:/src/demo") is True
    assert calls == []
    assert "Usage: editor" in dashboard.state.status

    assert dashboard.handle("editor vscode") is True
    assert calls == []
    assert "Usage: editor vscode|cursor|jetbrains --target REPO" in dashboard.state.status

    assert dashboard.handle("editor vscode --target C:/src/demo") is True
    assert calls[-1].command == "editor"
    assert calls[-1].editor_command == "vscode"
    assert calls[-1].editor_target == "C:/src/demo"
    assert calls[-1].apply is False
    assert dashboard.state.pending.label == "editor vscode"

    assert dashboard.handle("apply") is True
    assert calls[-1].apply is True
    assert dashboard.state.pending is None
    assert "Applied reviewed plan" in dashboard.state.status
    dashboard.renderer.render(dashboard.state)
    assert "[editor]" in "\n".join(_written)


def test_service_errors_are_shown_without_a_traceback(monkeypatch):
    calls: list = []
    monkeypatch.setattr(tui, "build_report", _fake_report(calls, error=OSError("workspace unavailable")))
    written: list[str] = []
    dashboard = tui.Dashboard(writer=written.append)

    assert dashboard.handle("doctor") is True
    dashboard.renderer.render(dashboard.state)
    output = "\n".join(written)
    assert "workspace unavailable" in output
    assert "Traceback" not in output
    assert dashboard.state.lines == ["Error: workspace unavailable"]


def test_run_loop_renders_help_then_quits(monkeypatch):
    inputs = iter(["help", "quit"])
    dashboard, calls, written = _dashboard(monkeypatch, reader=lambda _prompt: next(inputs))

    assert dashboard.run() == 0
    output = "\n".join(written)
    assert "[help]" in output
    assert "Commands (all local" in output
    assert [args.command for args in calls] == ["status", "doctor"]


def test_cli_forwards_tui_flags(monkeypatch):
    forwarded: list[str] = []
    monkeypatch.setattr(tui, "main", lambda argv: forwarded.extend(argv) or 0)
    argv = [
        "tui",
        "--preferences",
        "C:/prefs.json",
        "--root",
        "C:/src",
        "--prompts-file",
        "C:/prompts.json",
        "--audit-log",
        "C:/audit.jsonl",
        "--no-color",
    ]
    assert cli.main(argv) == 0
    assert forwarded == [
        "--preferences",
        "C:/prefs.json",
        "--root",
        "C:/src",
        "--prompts-file",
        "C:/prompts.json",
        "--audit-log",
        "C:/audit.jsonl",
        "--no-color",
    ]


def test_tui_module_has_no_process_or_forge_surface():
    tree = ast.parse((ROOT / "github_command_center" / "tui.py").read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert not {"subprocess", "requests", "urllib", "webbrowser", "tkinter"} & imports
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Popen" for node in ast.walk(tree))
