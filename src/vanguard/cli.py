"""CLI diagnostics: workspace and DB health without leaking record contents."""

from __future__ import annotations

import argparse
import platform
import sqlite3
import sys
from pathlib import Path

from vanguard import __version__
from vanguard.application.health import build_health
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths


def run_diagnose(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="vanguard diagnose")
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--workspace", choices=["demo", "real"], default="real")
    args = ap.parse_args(argv)

    paths = AppPaths(data_root=args.data_dir)
    paths.ensure()
    ws = open_or_create_workspace(paths, args.workspace)
    report = build_health(paths, ws)

    # Qt versions without requiring a display when possible
    qt_line = "Qt: not loaded"
    plugin = "n/a"
    try:
        import PySide6
        from PySide6.QtCore import qVersion
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([sys.argv[0]])
        qt_line = f"PySide6 {PySide6.__version__} | Qt {qVersion()}"
        if isinstance(app, QApplication):
            plugin = app.platformName()
        else:
            plugin = "unknown"
    except (ImportError, RuntimeError) as exc:  # pragma: no cover - environment specific
        qt_line = f"Qt unavailable: {exc}"

    lines = [
        f"VANGUARD OS {__version__}",
        f"Python {platform.python_version()} | {platform.platform()}",
        qt_line,
        f"Qt platform plugin: {plugin}",
        f"SQLite {sqlite3.sqlite_version}",
        f"Data dir: {paths.data_root}",
        f"Workspace: {report.kind} ({report.workspace_id})",
        f"Schema version: {report.schema_version}",
        f"Foreign keys: {report.foreign_keys}",
        f"Integrity: {report.integrity}",
        f"Counts: {report.counts}",
        f"Last backup: {report.last_backup or 'No backup yet'}",
    ]
    print("\n".join(lines))
    return 0 if report.integrity == "ok" and report.foreign_keys == 1 else 1
