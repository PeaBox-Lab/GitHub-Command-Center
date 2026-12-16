"""Headless, local-first CLI for the same services used by the desktop app.

The CLI never opens a forge, launches an agent or sends telemetry. Git-only
commands work offline. ``sync`` and ``task`` are dry-run by default; ``--apply``
is the explicit human decision to run the planned operation. Remote sync is the
only CLI path that can contact a Git remote, and only after ``--apply``.

The argument parser lives in :mod:`github_command_center.cli_parser` and the
report builders in :mod:`github_command_center.cli_reports`; this module keeps
the public entry point and re-exports the shared names.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Callable, Sequence

from .cli_parser import (
    CLI_COMMANDS,
    EDITOR_ADAPTERS,
    REPORT_COMMANDS,
    SYNC_OPERATIONS,
    build_parser,
)
from .cli_reports import build_report, report_namespace
from .core.error_boundary import HANDLED_EXCEPTIONS


def _emit(args: argparse.Namespace, payload: dict, lines: Sequence[str], code: int = 0) -> int:
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        for line in lines:
            print(line)
    return code


def _cmd_tui(args: argparse.Namespace) -> int:
    from .tui import main as tui_main

    forwarded: list[str] = []
    if args.preferences:
        forwarded.extend(["--preferences", args.preferences])
    for root in args.roots or ():
        forwarded.extend(["--root", root])
    if args.prompts_file:
        forwarded.extend(["--prompts-file", args.prompts_file])
    if args.audit_log:
        forwarded.extend(["--audit-log", args.audit_log])
    if args.no_color:
        forwarded.append("--no-color")
    return tui_main(forwarded)


def _emit_report(args: argparse.Namespace) -> int:
    payload, lines, code = build_report(args)
    return _emit(args, payload, lines, code)


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    command: _emit_report for command in REPORT_COMMANDS
}
HANDLERS["tui"] = _cmd_tui


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return HANDLERS[args.command](args)
    except HANDLED_EXCEPTIONS as exc:
        print(f"gccc: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "CLI_COMMANDS",
    "EDITOR_ADAPTERS",
    "REPORT_COMMANDS",
    "SYNC_OPERATIONS",
    "build_parser",
    "build_report",
    "main",
    "report_namespace",
]
