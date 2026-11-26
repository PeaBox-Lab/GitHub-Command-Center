"""Single source of truth helpers for release scripts.

The authoritative version lives in ``github_command_center/__init__.py``.
Scripts read it with ``ast`` so they work on Python 3.10 where ``tomllib`` is
not available and without importing the GUI package.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INIT = ROOT / "github_command_center" / "__init__.py"


def project_version() -> str:
    tree = ast.parse(INIT.read_text(encoding="utf-8"), filename=str(INIT))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    return ast.literal_eval(node.value)
    raise RuntimeError(f"No __version__ found in {INIT}")


def artifact_stem() -> str:
    return f"github_command_center_python_v{project_version()}"
