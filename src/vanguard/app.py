"""Application startup: paths, workspace, shell. No business logic here."""

from __future__ import annotations

import argparse
import json
import os
import platform
import resource
import sqlite3
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from vanguard import __version__
from vanguard.application.maintenance import daily_backup_if_due
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings
from vanguard.presentation.shell import ShellWindow

T0 = time.perf_counter()


def peak_rss_kb() -> int:
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def process(app: QtWidgets.QApplication, ms: int) -> None:
    end = time.perf_counter() + ms / 1000
    while time.perf_counter() < end:
        app.processEvents(QtCore.QEventLoop.ProcessEventsFlag.AllEvents, 50)


def env_record(app: QtWidgets.QApplication) -> dict[str, object]:
    import sqlite3

    import PySide6
    from PySide6.QtCore import qVersion

    plugin = ""
    try:
        plugin = app.platformName()
    except (AttributeError, RuntimeError):
        plugin = ""
    return {
        "app_version": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "pyside6": PySide6.__version__,
        "qt": qVersion(),
        "sqlite": sqlite3.sqlite_version,
        "qt_platform_plugin": plugin,
        "QT_QPA_PLATFORM": os.environ.get("QT_QPA_PLATFORM", ""),
        "XDG_SESSION_TYPE": os.environ.get("XDG_SESSION_TYPE", ""),
        "WAYLAND_DISPLAY": os.environ.get("WAYLAND_DISPLAY", ""),
        "DISPLAY": os.environ.get("DISPLAY", ""),
    }


def take_screenshots(app: QtWidgets.QApplication, win: ShellWindow, out: Path) -> dict[str, str]:
    out.mkdir(parents=True, exist_ok=True)
    shots: dict[str, str] = {}

    def snap(name: str) -> None:
        process(app, 200)
        path = out / f"{name}.png"
        win.grab().save(str(path))
        shots[name] = str(path)

    # Demo / light
    if win.workspace.kind != "demo":
        win.workspace_combo.setCurrentIndex(1)
        process(app, 200)
    win.apply_theme("light")
    win.tabs.setCurrentIndex(0)
    snap("01_overview_demo_light")

    # Planned tab
    win.tabs.setCurrentIndex(3)  # Financials (Planned)
    snap("02_planned_tab_light")

    # Dark
    win.apply_theme("dark")
    win.tabs.setCurrentIndex(0)
    snap("03_overview_demo_dark")

    # Real empty
    win.apply_theme("light")
    win.workspace_combo.setCurrentIndex(0)
    process(app, 200)
    win.tabs.setCurrentIndex(0)
    snap("04_overview_real_empty_light")

    # Narrow / tiled-ish
    win.resize(1100, 700)
    process(app, 200)
    snap("05_narrow_tiled_light")

    # Sample badge close-up: full window already shows it; restore size
    win.resize(1366, 768)
    win.workspace_combo.setCurrentIndex(1)
    process(app, 200)
    snap("06_sample_badge_demo_light")

    return shots


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="vanguard-os", description="VANGUARD OS")
    ap.add_argument("--version", action="store_true", help="print version and exit")
    ap.add_argument("--data-dir", type=Path, help="override data directory")
    ap.add_argument(
        "--workspace",
        choices=["demo", "real"],
        help="workspace to open (default: last used or real)",
    )
    ap.add_argument("--smoke", action="store_true", help="open, show, exit 0")
    ap.add_argument("--screenshots", type=Path, help="write shell screenshots to this folder")
    ap.add_argument("--report", type=Path, help="write JSON environment/timing report")
    ap.add_argument("--hold-ms", type=int, default=0, help="with --smoke: keep window open")
    ap.add_argument(
        "--screenshot",
        type=Path,
        help="save one PNG of the main window after it is shown",
    )
    return ap


def run_gui(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Allow `python -m vanguard diagnose ...` via __main__
    if argv and argv[0] == "diagnose":
        from vanguard.cli import run_diagnose

        return run_diagnose(argv[1:])

    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        print(__version__)
        return 0

    paths = AppPaths(data_root=args.data_dir)
    paths.ensure()
    settings = load_settings(paths.settings_file())
    kind = args.workspace or str(settings.get("last_workspace", "real"))
    if kind not in {"demo", "real"}:
        kind = "real"

    # QApplication must be created before widgets.
    app = QtWidgets.QApplication([sys.argv[0]])
    app.setApplicationName("VANGUARD OS")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")

    workspace = open_or_create_workspace(paths, kind)
    backup_error = ""
    try:
        daily_backup_if_due(paths, workspace)
    except (OSError, RuntimeError, sqlite3.Error, ValueError):
        backup_error = "Daily backup failed; open Settings & Data to retry."
    win = ShellWindow(paths, workspace)
    win.show()
    if backup_error:
        win.settings_data_page.notice.setText(backup_error)
        win.status_backup.setText(backup_error)
    process(app, 250)
    startup_s = time.perf_counter() - T0

    report: dict[str, object] = env_record(app)
    report["startup_to_shown_seconds"] = round(startup_s, 3)
    report["peak_rss_kb"] = peak_rss_kb()
    report["workspace_kind"] = workspace.kind
    report["data_dir"] = str(paths.data_root)

    if args.screenshots:
        report["screenshots"] = take_screenshots(app, win, Path(args.screenshots))
        report["peak_rss_kb"] = peak_rss_kb()

    if args.screenshot:
        process(app, 200)
        win.grab().save(str(args.screenshot))

    if args.hold_ms > 0:
        process(app, args.hold_ms)

    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")

    if args.smoke or args.screenshots or args.report:
        print(json.dumps(report, indent=2, ensure_ascii=False))

    if args.smoke or args.screenshots:
        win.close()
        return 0
    return app.exec()
