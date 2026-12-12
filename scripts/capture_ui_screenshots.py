"""Capture screenshots of the seven unified-shell views.

Maintainer tool for UI reviews: run locally on an interactive desktop.

    python scripts/capture_ui_screenshots.py [--output docs/screenshots]

Requires Pillow (`pip install pillow`). The app opens visibly for a few
seconds; workspace discovery is stubbed out and a throwaway preferences
file is used, so nothing on the machine is scanned or changed.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

VIEW_IDS = ("home", "changes", "history", "branches", "sync", "forge", "tools")


def main(argv: list[str] | None = None) -> int:
    # Align Tk coordinates with physical pixels so ImageGrab crops the
    # window exactly (Windows DPI scaling otherwise offsets the bbox).
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "docs" / "screenshots"))
    args = parser.parse_args(argv)

    try:
        from PIL import ImageGrab
    except ImportError:
        print("Pillow is required: python -m pip install pillow", file=sys.stderr)
        return 2

    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(Path(tempfile.mkdtemp()) / "prefs.json")

    shell.PreferencesService = TempPreferences  # type: ignore[assignment]
    shell.discover_repositories = lambda *_args, **_kwargs: []  # type: ignore[assignment]

    app = shell.CommandCenterApp(auto_onboard=False)
    saved: list[Path] = []
    try:
        width = min(1400, app.winfo_screenwidth() - 40)
        height = min(880, app.winfo_screenheight() - 40)
        app.geometry(f"{width}x{height}+20+20")
        app.deiconify()
        app.lift()
        try:
            app.attributes("-topmost", True)
        except Exception:
            pass
        app.focus_force()
        for view_id in VIEW_IDS:
            app.show_view(view_id)
            for _ in range(10):
                app.update()
                time.sleep(0.05)
            time.sleep(0.25)
            app.update_idletasks()
            x = app.winfo_rootx()
            y = app.winfo_rooty()
            bbox = (x, y, x + app.winfo_width(), y + app.winfo_height())
            target = output / f"{view_id}.png"
            ImageGrab.grab(bbox).save(target)
            saved.append(target)
            print(target)
    finally:
        app.destroy()
    return 0 if len(saved) == len(VIEW_IDS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
