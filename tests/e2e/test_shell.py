"""E2E smoke: shell launches, tabs labelled, keyboard shortcuts, theme."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import TABS, ShellWindow


@pytest.fixture()
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    assert isinstance(app, QtWidgets.QApplication)
    return app


def test_shell_tabs_and_sample_badge(qapp: QtWidgets.QApplication, tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()
    assert win.sample_badge.isVisible()
    labels = [win.tabs.tabText(i) for i in range(win.tabs.count())]
    assert labels[:4] == ["Overview", "Companies", "Data Desk", "Financials"]
    assert "Valuation" in labels and "Valuation (Planned)" not in labels
    assert "Banking" in labels and "Banking (Planned)" not in labels
    assert "Credit" in labels and "Credit (Planned)" not in labels
    planned = [t for t in labels if "(Planned)" in t]
    assert len(planned) == 6
    assert "(Planned)" not in win.search.placeholderText()
    win.close()


def test_real_has_no_sample_badge(qapp: QtWidgets.QApplication, tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "real")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()
    assert not win.sample_badge.isVisible()
    assert (
        "empty" in win.overview.onboarding.text().lower()
        or "Level 01" in win.overview.onboarding.text()
    )
    win.close()


def test_theme_toggle_persists(qapp: QtWidgets.QApplication, tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "real")
    win = ShellWindow(paths, ws)
    win.apply_theme("dark")
    assert win.theme_name == "dark"
    win.close()
    ws2 = open_or_create_workspace(paths, "real")
    win2 = ShellWindow(paths, ws2)
    assert win2.theme_name == "dark"
    win2.apply_theme("light")
    win2.close()


def test_keyboard_shortcuts(qapp: QtWidgets.QApplication, tmp_path: Path) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()
    win.tabs.setCurrentIndex(0)
    # Ctrl+Tab cycles
    QTest.keyClick(win, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier)
    qapp.processEvents()
    assert win.tabs.currentIndex() == 1
    # Ctrl+K focuses search
    QTest.keyClick(win, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    qapp.processEvents()
    assert win.search.hasFocus()
    # Collapse left panel
    before = win.splitter.sizes()[0]
    QTest.keyClick(win, Qt.Key.Key_BracketLeft, Qt.KeyboardModifier.ControlModifier)
    qapp.processEvents()
    after = win.splitter.sizes()[0]
    assert after == 0 or after != before or before == 0
    win.close()


def test_tab_inventory_matches_plan() -> None:
    assert len(TABS) == 13
    assert TABS[:4] == [
        ("Overview", True),
        ("Companies", True),
        ("Data Desk", True),
        ("Financials", True),
    ]
    assert TABS[4] == ("Banking", True)
    # Valuation live at Level 04; Credit live at Level 06
    assert ("Valuation", True) in TABS
    assert ("Credit", True) in TABS
    planned_names = [n for n, impl in TABS if not impl]
    assert planned_names == [
        "Screener",
        "Portfolio",
        "Macro",
        "Research",
        "Academy",
        "Settings & Data",
    ]
