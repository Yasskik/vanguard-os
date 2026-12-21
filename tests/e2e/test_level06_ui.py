"""Level 06 e2e: Credit tab live, DEMO-CORP dossier, schedule values visible."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QTabWidget

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.presentation.shell import TABS, ShellWindow


@pytest.fixture()
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


def test_credit_tab_live_and_not_planned(qapp, tmp_path: Path) -> None:
    assert ("Credit", True) in TABS
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    qapp.processEvents()
    tabs: QTabWidget = win.tabs
    texts = [tabs.tabText(i) for i in range(tabs.count())]
    assert "Credit" in texts
    assert "Credit (Planned)" not in texts
    conn = connect(ws.db_path, create=False)
    try:
        corp = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
        assert corp is not None
        issuer_id = corp.id
    finally:
        conn.close()
    win._on_issuer_selected(issuer_id)
    qapp.processEvents()
    # Switch to Credit
    for i in range(tabs.count()):
        if tabs.tabText(i) == "Credit":
            tabs.setCurrentIndex(i)
            break
    qapp.processEvents()
    page = win.credit_page
    assert page.badge_lbl.text() == "HYPOTHETICAL"
    assert page.schedule_table.rowCount() == 4
    assert page.schedule_table.item(0, 4).text() == "21.00"
    assert page.coverage_table.rowCount() >= 1
    # Bank unavailable message
    conn = connect(ws.db_path, create=False)
    try:
        bank = companies_repo.get_issuer_by_code(conn, "DEMO-BANK")
        assert bank is not None
        bank_id = bank.id
    finally:
        conn.close()
    win._on_issuer_selected(bank_id)
    qapp.processEvents()
    assert "not designed" in page.empty_lbl.text().casefold()
