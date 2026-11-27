"""Safety and UI wiring for multi-repository fleet operations."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import pytest

from github_command_center.services.fleet_operations_service import (
    CHECKOUT,
    EXEC,
    FETCH,
    GREP,
    PULL,
    PUSH,
    STATUS,
    FleetOperationsService,
    FleetReport,
    FleetResult,
)
from github_command_center.services.workspace_discovery import RepositoryInfo


def repo(name: str, **kwargs) -> RepositoryInfo:
    path = Path("workspace") / name
    return RepositoryInfo(path=path, name=name, **kwargs)


class FleetOperationsTests(unittest.TestCase):
    def test_status_uses_cached_state_without_running_git(self):
        def runner(_path, _args):
            raise AssertionError("status must not run Git when state is cached")

        service = FleetOperationsService(runner)
        report = service.run(
            STATUS,
            [repo("api", branch="main", changed=2)],
            refresh_state=False,
        )
        self.assertEqual(report.results[0].action, "report")
        self.assertIn("2 changes", report.results[0].reason)
        self.assertEqual(report.summary["report"], 1)

    def test_fetch_is_planned_by_default_and_only_runs_when_asked(self):
        calls = []
        service = FleetOperationsService(lambda path, args: calls.append((path, args)) or "ok")

        plan = service.run(FETCH, [repo("api")], refresh_state=False)
        self.assertEqual(plan.results[0].action, "planned")
        self.assertFalse(calls)
        self.assertTrue(plan.dry_run)

        live = service.run(FETCH, [repo("api")], dry_run=False, refresh_state=False)
        self.assertEqual(live.results[0].action, "run")
        self.assertEqual(calls[0][1], ("fetch", "--all", "--prune"))

    def test_pull_skips_dirty_and_divergent_worktrees(self):
        calls = []
        service = FleetOperationsService(lambda _path, args: calls.append(args) or "ok")
        report = service.run(
            PULL,
            [
                repo("dirty", changed=1, upstream="origin/main", behind=1),
                repo("detached"),
                repo("divergent", upstream="origin/main", ahead=2, behind=3),
                repo("current", upstream="origin/main"),
                repo("behind", upstream="origin/main", behind=4),
            ],
            refresh_state=False,
        )
        actions = [result.action for result in report.results]
        reasons = [result.reason for result in report.results]
        self.assertEqual(actions, ["skipped", "skipped", "skipped", "skipped", "planned"])
        self.assertIn("uncommitted", reasons[0])
        self.assertIn("no upstream", reasons[1])
        self.assertIn("divergent", reasons[2])
        self.assertIn("up to date", reasons[3])
        self.assertFalse(calls)

        live = service.run(
            PULL,
            [repo("behind", upstream="origin/main", behind=4)],
            dry_run=False,
            refresh_state=False,
        )
        self.assertEqual(live.results[0].action, "run")
        self.assertEqual(calls[0], ("pull", "--ff-only"))

    def test_push_skips_behind_and_already_pushed_worktrees(self):
        calls = []
        service = FleetOperationsService(lambda _path, args: calls.append(args) or "ok")
        report = service.run(
            PUSH,
            [
                repo("behind", upstream="origin/main", behind=1),
                repo("current", upstream="origin/main"),
                repo("ahead", upstream="origin/main", ahead=2),
            ],
            dry_run=False,
            refresh_state=False,
        )
        self.assertEqual([item.action for item in report.results], ["skipped", "skipped", "run"])
        self.assertIn("behind the remote", report.results[0].reason)
        self.assertEqual(calls[0], ("push",))

    def test_checkout_requires_a_safe_branch_and_clean_worktree(self):
        service = FleetOperationsService(lambda _path, _args: "ok")
        with self.assertRaises(ValueError):
            service.run(CHECKOUT, [repo("api")], branch="")
        with self.assertRaises(ValueError):
            service.run(CHECKOUT, [repo("api")], branch="--upload-pack=x")

        calls = []
        service = FleetOperationsService(lambda _path, args: calls.append(args) or "ok")
        report = service.run(
            CHECKOUT,
            [repo("dirty", changed=1), repo("clean")],
            branch="feature/fleet",
            refresh_state=False,
        )
        self.assertEqual(report.results[0].action, "skipped")
        self.assertEqual(report.results[1].action, "planned")
        self.assertFalse(calls)

        service.run(
            CHECKOUT,
            [repo("clean")],
            dry_run=False,
            branch="feature/fleet",
            refresh_state=False,
        )
        self.assertEqual(calls[0], ("checkout", "-b", "feature/fleet"))

    def test_grep_searches_tracked_files_without_a_shell(self):
        calls = []
        service = FleetOperationsService(lambda _path, args: calls.append(args) or "api.py:1:token")

        plan = service.run(GREP, [repo("api")], argument="token")
        self.assertEqual(plan.results[0].action, "planned")
        self.assertFalse(calls)

        live = service.run(GREP, [repo("api")], dry_run=False, argument="token")
        self.assertEqual(live.results[0].action, "run")
        self.assertEqual(calls[0], ("grep", "-n", "-I", "-e", "token", "--"))
        with self.assertRaises(ValueError):
            service.run(GREP, [repo("api")], argument="")

    def test_exec_uses_the_command_runner_with_parsed_argv(self):
        git_calls = []
        command_calls = []
        service = FleetOperationsService(
            lambda _path, args: git_calls.append(args) or "unexpected",
            command_runner=lambda path, args: command_calls.append((path.name, args)) or "ok",
        )
        plan = service.run(EXEC, [repo("api")], argument="python -m pytest -q")
        self.assertEqual(plan.results[0].action, "planned")
        self.assertFalse(command_calls)

        live = service.run(
            EXEC,
            [repo("api")],
            dry_run=False,
            argument="python -m pytest -q",
        )
        self.assertEqual(live.results[0].action, "run")
        self.assertEqual(command_calls[0][1], ("python", "-m", "pytest", "-q"))
        self.assertFalse(git_calls)
        with self.assertRaises(ValueError):
            service.run(EXEC, [repo("api")], argument="")

    def test_results_keep_input_order_and_isolate_failures(self):
        def runner(path, _args):
            if path.name == "broken":
                raise RuntimeError("git exploded")
            return "done"

        names = ["first", "broken", "last"]
        service = FleetOperationsService(runner, max_workers=3)
        report = service.run(
            FETCH,
            [repo(name) for name in names],
            dry_run=False,
            refresh_state=False,
        )
        self.assertEqual([item.name for item in report.results], names)
        self.assertEqual(report.results[1].action, "error")
        self.assertIn("git exploded", report.results[1].reason)
        self.assertEqual(report.summary["run"], 2)
        self.assertEqual(report.summary["error"], 1)

    def test_report_json_round_trip(self):
        report = FleetReport(
            operation=FETCH,
            dry_run=True,
            results=[
                FleetResult(
                    path="/workspace/api",
                    name="api",
                    operation=FETCH,
                    action="planned",
                    reason="Fetch is read-only",
                )
            ],
        )
        restored = FleetReport.from_dict(json.loads(report.to_json()))
        self.assertEqual(restored.operation, FETCH)
        self.assertEqual(restored.generated_at, report.generated_at)
        self.assertEqual(restored.summary["planned"], 1)
        self.assertEqual(restored.results[0].name, "api")


def test_fleet_center_plans_through_the_shell(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell
    from github_command_center.ui.fleet_operations import FleetOperationsCenter

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        app.repositories = [repo("api", branch="main")]
        seen = {}

        def fake_run(operation, repositories, *, dry_run, branch, argument, on_done):
            seen.update(
                operation=operation,
                count=len(repositories),
                dry_run=dry_run,
                branch=branch,
                argument=argument,
            )
            on_done(
                FleetReport(
                    operation=operation,
                    dry_run=dry_run,
                    results=[
                        FleetResult(
                            path="/workspace/api",
                            name="api",
                            operation=operation,
                            action="planned",
                            reason="Fetch is read-only",
                        )
                    ],
                ),
                None,
            )

        monkeypatch.setattr(app, "run_fleet_operation", fake_run)
        center = FleetOperationsCenter(app)
        center.operation.set("Fetch")
        center._plan()
        assert seen == {
            "operation": FETCH,
            "count": 1,
            "dry_run": True,
            "branch": "",
            "argument": "",
        }
        assert len(center.result_tree.get_children()) == 1
        assert "planned" in center.summary.get()
    finally:
        app.destroy()


if __name__ == "__main__":
    unittest.main()
