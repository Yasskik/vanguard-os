"""E2E UI tests for Level 02: Companies, Arabic search, Data Desk, Source Inspector."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6 import QtWidgets

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import ShellWindow

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture()
def qapp() -> QtWidgets.QApplication:
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    assert isinstance(app, QtWidgets.QApplication)
    return app


def test_level02_companies_arabic_search_and_source_inspector(
    qapp: QtWidgets.QApplication, tmp_path: Path
) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()

    # Left-panel live Arabic search filters Universe to DEMO-CORP
    win.search.setText("الأرز")
    qapp.processEvents()
    assert win.left_panel.count() == 1
    assert "DEMO-CORP" in win.left_panel.item(0).text()
    win.search.clear()
    qapp.processEvents()
    assert win.left_panel.count() >= 2

    # Companies tab shows ticker history (CMFG -> CEDR)
    win.tabs.setCurrentIndex(1)
    qapp.processEvents()
    assert win.companies_page.table.rowCount() >= 2
    # Select DEMO-CORP (which has 2 ticker intervals: CMFG -> CEDR)
    for r in range(win.companies_page.table.rowCount()):
        if "DEMO-CORP" in win.companies_page.table.item(r, 0).text():
            win.companies_page.table.selectRow(r)
            break
    qapp.processEvents()
    assert win.companies_page.ticker_table.rowCount() == 2

    # Data Desk tab shows committed facts & populates right-panel Source Inspector
    win.tabs.setCurrentIndex(2)
    qapp.processEvents()
    assert win.data_desk_page.facts_table.rowCount() > 0
    assert win.data_desk_page.recon_table.rowCount() >= 2
    assert "synthetic_corporate_source.md" in win.src_file.toolTip()
    assert "Verified" in win.src_verified.text()

    # Stage CSV and cancel leaves staged card hidden
    win.data_desk_page.stage_file(FIXTURES / "synthetic_corporate_facts.csv")
    qapp.processEvents()
    assert win.data_desk_page.stage_card.isVisible()
    win.data_desk_page.cancel_staged()
    qapp.processEvents()
    assert not win.data_desk_page.stage_card.isVisible()
    win.close()
