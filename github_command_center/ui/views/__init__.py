"""Lazy-loaded views for the command center shell.

Each module exposes ``build(app, parent)`` and returns an object with a
``refresh()`` method. Views are imported only when first opened, which keeps
startup time flat as features grow.
"""

VIEW_MODULES = {
    "home": "github_command_center.ui.views.home",
    "changes": "github_command_center.ui.views.changes",
    "history": "github_command_center.ui.views.history",
    "branches": "github_command_center.ui.views.branches",
    "sync": "github_command_center.ui.views.sync",
    "forge": "github_command_center.ui.views.forge",
    "tools": "github_command_center.ui.views.tools",
}

__all__ = ["VIEW_MODULES"]
