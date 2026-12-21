"""Capture Level 04 Forecast + Valuation screenshots (light, dark, narrow)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QPushButton,
    QTabWidget,
)

from vanguard.application.valuation import run_corporate_valuation  # noqa: E402
from vanguard.application.workspaces import open_or_create_workspace  # noqa: E402
from vanguard.infrastructure.db import connect  # noqa: E402
from vanguard.infrastructure.paths import AppPaths  # noqa: E402
from vanguard.infrastructure.repositories import companies_repo, forecast_repo  # noqa: E402
from vanguard.infrastructure.valuation_pdf import write_valuation_snapshot_pdf  # noqa: E402
from vanguard.presentation.shell import ShellWindow  # noqa: E402


def grab(win: ShellWindow, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pix = win.grab()
    pix.save(str(path), "PNG")
    print("saved", path, pix.width(), "x", pix.height())


def select_tab(tabs: QTabWidget, text: str) -> None:
    for i in range(tabs.count()):
        if text in tabs.tabText(i):
            tabs.setCurrentIndex(i)
            return
    raise RuntimeError(f"tab {text!r} not found")


def check_buttons(win: ShellWindow) -> None:
    """Report any visible button whose text does not fit (clipped label)."""
    for btn in win.findChildren(QPushButton):
        if not btn.isVisible():
            continue
        need = btn.fontMetrics().horizontalAdvance(btn.text())
        if btn.width() < need:
            print("CLIPPED BUTTON", repr(btn.text()), btn.width(), "<", need)


def main() -> int:
    out = ROOT / "evidence" / "level-04" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)

    data = ROOT / ".screenshot-data-l04"
    if data.exists():
        shutil.rmtree(data)
    data.mkdir()
    paths = AppPaths(data_root=data / "data", config_root=data / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    app.processEvents()

    conn = connect(ws.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    app.processEvents()

    fin = win.financials_page

    # Financials -> Forecast (light)
    win.apply_theme("light")
    select_tab(win.tabs, "Financials")
    select_tab(fin.subtabs, "Forecast")
    fin.forecast_panel._reload()
    app.processEvents()
    grab(win, out / "01_forecast_light.png")

    # Valuation light
    select_tab(win.tabs, "Valuation")
    win.valuation_page._reload()
    app.processEvents()
    grab(win, out / "02_valuation_dcf_light.png")

    # Sensitivity sub-tab
    for child in win.valuation_page.findChildren(QTabWidget):
        select_tab(child, "Sensitivity")
    app.processEvents()
    grab(win, out / "03_valuation_sensitivity_light.png")

    # Dark valuation
    win.apply_theme("dark")
    app.processEvents()
    grab(win, out / "04_valuation_dark.png")

    # Forecast dark
    select_tab(win.tabs, "Financials")
    select_tab(fin.subtabs, "Forecast")
    app.processEvents()
    grab(win, out / "05_forecast_dark.png")

    # Narrow valuation
    win.apply_theme("light")
    win.resize(1024, 720)
    select_tab(win.tabs, "Valuation")
    app.processEvents()
    app.processEvents()
    grab(win, out / "06_valuation_narrow_1024.png")
    check_buttons(win)

    # Narrow forecast
    select_tab(win.tabs, "Financials")
    select_tab(fin.subtabs, "Forecast")
    app.processEvents()
    app.processEvents()
    grab(win, out / "07_forecast_narrow_1024.png")
    check_buttons(win)

    # Sample PDF snapshot
    reports = ROOT / "evidence" / "level-04" / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    conn = connect(ws.db_path, create=False)
    try:
        vb = run_corporate_valuation(conn, corp.id, use_demo_defaults=True)
        pdf_path = reports / "DEMO-CORP_valuation_snapshot.pdf"
        sha = write_valuation_snapshot_pdf(pdf_path, vb, title="DEMO-CORP Valuation Snapshot")
        forecast_repo.save_model_snapshot(
            conn,
            kind="valuation",
            run_id=vb.valuation_run_id,
            issuer_id=corp.id,
            title="DEMO-CORP sample snapshot",
            assumptions={"wacc": str(vb.result.wacc), "g": str(vb.result.growth)},
            result={
                "ev": None
                if vb.result.enterprise_value is None
                else format(vb.result.enterprise_value, "f"),
                "vps": None
                if vb.result.value_per_share is None
                else format(vb.result.value_per_share, "f"),
            },
            pdf_path=str(pdf_path),
            pdf_sha256=sha,
        )
        conn.commit()
        print("pdf", pdf_path, "sha", sha[:16], "status", vb.result.status.value)
        print(
            "cash2026",
            vb.forecast.result.years[0].cash,
            "fcff2026",
            vb.forecast.result.years[0].fcff,
        )
    finally:
        conn.close()

    doc = QPdfDocument()
    doc.load(str(pdf_path))
    print("pdf_pages", doc.pageCount())
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
