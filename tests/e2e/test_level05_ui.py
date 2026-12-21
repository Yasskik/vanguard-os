"""E2E UI tests for Level 05 Banking tab and bank valuation eligibility."""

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


def test_banking_tab_live_for_demo_bank(tmp_path: Path, qapp: QApplication) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()

    conn = connect(win.workspace.db_path, create=False)
    try:
        bank = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-BANK")
    finally:
        conn.close()
    win._on_issuer_selected(bank.id)
    qapp.processEvents()

    bank_idx = None
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == "Banking":
            bank_idx = i
            break
    assert bank_idx is not None, "Banking should be a live tab"
    assert "(Planned)" not in win.tabs.tabText(bank_idx)
    win.tabs.setCurrentIndex(bank_idx)
    qapp.processEvents()

    page = win.banking_page
    page._reload()
    qapp.processEvents()
    assert page._bundle is not None
    assert page._bundle.available
    assert page.evidence.rowCount() >= 8
    # KPI cards populated
    npl_text = page._kpi_cards["BANK.NPL"].text()
    assert "5.00%" in npl_text or "Ready" in npl_text

    page._run_stress()
    qapp.processEvents()
    assert page.stress_table.rowCount() >= 8
    assert "Unsupported" in page.stress_car.text() or "CAR" in page.stress_car.text()

    page._run_valuation()
    qapp.processEvents()
    assert page.val_table.rowCount() >= 3
    assert (
        "BLOCKED" in page.fcff_block.text() or "not eligible" in page.fcff_block.text().casefold()
    )


def test_valuation_tab_blocks_fcff_for_bank(tmp_path: Path, qapp: QApplication) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()

    conn = connect(win.workspace.db_path, create=False)
    try:
        bank = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-BANK")
    finally:
        conn.close()
    win._on_issuer_selected(bank.id)
    qapp.processEvents()

    val_idx = None
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == "Valuation":
            val_idx = i
            break
    assert val_idx is not None
    win.tabs.setCurrentIndex(val_idx)
    qapp.processEvents()
    win.valuation_page._reload()
    qapp.processEvents()
    text = win.valuation_page.warn_lbl.text().casefold()
    assert "blocked" in text or "not eligible" in text
    assert "ke" in text or "cost of equity" in text
