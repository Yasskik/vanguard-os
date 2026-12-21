"""E2E UI tests for Level 03 Financials tab, Formula Inspector, Academy card, and Dossier dialog."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.dossier import DossierDialog
from vanguard.presentation.shell import ShellWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_financials_tab_inspector_learn_and_dossier_ui(tmp_path: Path, qapp: QApplication) -> None:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.show()
    qapp.processEvents()

    # Select DEMO-CORP (seeded corporate issuer with 2024 & 2025 statements)
    from vanguard.infrastructure.db import connect as _connect
    from vanguard.infrastructure.repositories import companies_repo as _crepo

    _c = _connect(win.workspace.db_path, create=False)
    try:
        _corp = next(i for i in _crepo.list_issuers(_c) if i.code == "DEMO-CORP")
    finally:
        _c.close()
    win._on_issuer_selected(_corp.id)
    qapp.processEvents()

    # Switch to Financials tab (index 3)
    win.tabs.setCurrentIndex(3)
    qapp.processEvents()

    fin = win.financials_page
    assert fin._view is not None
    assert fin.stmt_table.rowCount() >= 20
    assert fin.ratio_table.rowCount() == 14

    # Click a ratio row -> populates Formula Inspector
    fin._on_ratio_row_clicked(0, 0)
    qapp.processEvents()
    assert "NWC" in win.frm_metric.text() or "Working" in win.frm_metric.text()
    assert win.learn_inspected_btn.isEnabled()

    # Switch between chart types without errors
    for idx in range(4):
        fin.chart_panel.chart_combo.setCurrentIndex(idx)
        qapp.processEvents()

    # Open Academy dialog non-modally to verify rendering
    from vanguard.infrastructure.db import connect

    conn = connect(win.workspace.db_path, create=False)
    try:
        adlg = AcademyLessonDialog(
            conn, "FS.ROE", live_result=fin._view.latest_metrics.get("FS.ROE"), parent=win
        )
        adlg.show()
        qapp.processEvents()
        adlg.close()

        ddlg = DossierDialog(conn, win.workspace.path, fin._view, parent=win)
        ddlg.show()
        qapp.processEvents()
        assert ddlg.view_combo.currentText() == "No view"
        ddlg.close()
    finally:
        conn.close()

    # Toggle theme cleanly
    win.toggle_theme()
    qapp.processEvents()
    win.close()
