"""E2E UI tests for Level 04 Forecast sub-tab and Valuation tab."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.presentation.shell import ShellWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_forecast_and_valuation_tabs(tmp_path: Path, qapp: QApplication) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()

    conn = connect(win.workspace.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    qapp.processEvents()

    # Financials -> Forecast sub-tab
    win.tabs.setCurrentIndex(3)
    qapp.processEvents()
    fin = win.financials_page
    # Find Forecast sub-tab index
    forecast_idx = None
    for i in range(fin.subtabs.count()):
        if fin.subtabs.tabText(i) == "Forecast":
            forecast_idx = i
            break
    assert forecast_idx is not None
    fin.subtabs.setCurrentIndex(forecast_idx)
    qapp.processEvents()
    fin.forecast_panel._reload()
    qapp.processEvents()
    assert fin.forecast_panel._bundle is not None
    assert fin.forecast_panel.fc_table.rowCount() > 10
    assert fin.forecast_panel.asm_table.rowCount() >= 10

    # Valuation tab — find by label
    val_idx = None
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == "Valuation":
            val_idx = i
            break
    assert val_idx is not None, "Valuation should be a live tab, not Planned"
    win.tabs.setCurrentIndex(val_idx)
    qapp.processEvents()
    val = win.valuation_page
    val._reload()
    qapp.processEvents()
    assert val._bundle is not None
    assert val.dcf_table.rowCount() >= 5
    assert val.heatmap._bundle is not None
    # Disclaimer forbids recommendation output (may mention the words while denying them)
    text = val.disclaimer.text().lower()
    assert "not a buy/hold/sell" in text or "never" in text
    assert "recommendation" in text
