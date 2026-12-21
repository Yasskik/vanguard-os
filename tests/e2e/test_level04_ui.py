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


def _select(win: ShellWindow, tab: str, subtab: str | None = None) -> None:
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == tab:
            win.tabs.setCurrentIndex(i)
    if subtab is not None:
        fin = win.financials_page
        for i in range(fin.subtabs.count()):
            if fin.subtabs.tabText(i) == subtab:
                fin.subtabs.setCurrentIndex(i)


def test_forecast_display_rounding_and_heading(tmp_path: Path, qapp: QApplication) -> None:
    from decimal import Decimal

    from vanguard.presentation.forecast_panel import _display_assumption

    assert _display_assumption(Decimal("0.1333333333333333333333333333"), "fraction") == "0.133333"
    assert _display_assumption(Decimal("133.833333333333"), "days") == "133.83"
    assert _display_assumption(Decimal("0.10"), "fraction") == "0.10"
    assert _display_assumption(Decimal(0), "currency") == "0.00"
    assert _display_assumption(None, "days") == "N/A"

    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    conn = connect(win.workspace.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    _select(win, "Financials", "Forecast")
    qapp.processEvents()
    fp = win.financials_page.forecast_panel
    fp._reload()
    qapp.processEvents()
    assert "(Base)" not in fp.scenario_lbl.text()
    assert fp.scenario_lbl.text().startswith("Scenario: Base · rev")
    stored: dict[str, Decimal | None] = {}
    assert fp._bundle is not None
    for a in fp._bundle.assumptions:
        stored[a.key] = a.value
    shown: dict[str, str] = {}
    for r in range(fp.asm_table.rowCount()):
        key_item = fp.asm_table.item(r, 0)
        val_item = fp.asm_table.item(r, 1)
        assert key_item is not None and val_item is not None
        shown[key_item.text()] = val_item.text()
        full = stored[key_item.text()]
        if full is not None:
            assert format(full, "f") in val_item.toolTip()
    assert shown["depreciation_rate"] == "0.133333"
    assert shown["dio_days"] == "73.00"
    assert shown["dpo_days"] == "133.83"
    # Full precision is preserved in the model (display rounding only).
    dep = stored["depreciation_rate"]
    assert dep is not None and len(format(dep, "f").split(".")[1]) > 6
    win.close()


def test_narrow_1024_valuation_buttons_and_cards_not_clipped(
    tmp_path: Path, qapp: QApplication
) -> None:
    from PySide6.QtWidgets import QLabel, QPushButton

    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1024, 720)
    win.show()
    conn = connect(win.workspace.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    _select(win, "Valuation")
    val = win.valuation_page
    val._reload()
    for _ in range(3):
        qapp.processEvents()
    for btn in val.findChildren(QPushButton):
        if btn.isVisible() and btn.text():
            need = btn.fontMetrics().horizontalAdvance(btn.text())
            assert btn.width() >= need, f"button {btn.text()!r} clipped"
    for card_label in val.findChildren(QLabel):
        if card_label.objectName() == "kvKey" and card_label.isVisible():
            text = card_label.text()
            if text in {"Terminal g", "Enterprise value", "Equity value", "Value / share"}:
                assert card_label.wordWrap()
                # Wrapped labels must be tall enough for every wrapped line.
                line_h = card_label.fontMetrics().height()
                lines = 2 if " " in text else 1
                assert card_label.height() >= lines * line_h, f"card label {text!r} clipped"
    assert "(Base)" not in val.title_lbl.text()

    # Forecast at 1024x720: stacked tables inside a scroll area, assumptions readable.
    _select(win, "Financials", "Forecast")
    for _ in range(3):
        qapp.processEvents()
    fp = win.financials_page.forecast_panel
    assert fp.asm_table.height() >= 150
    for btn in (fp.learn_btn, fp.refresh_btn):
        assert btn.width() >= btn.fontMetrics().horizontalAdvance(btn.text())
    win.close()
