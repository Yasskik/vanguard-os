#!/usr/bin/env python3
"""Capture Level 04 Forecast + Valuation screenshots (light, dark, narrow)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.infrastructure.repositories import forecast_repo
from vanguard.application.valuation import run_corporate_valuation
from vanguard.infrastructure.valuation_pdf import write_valuation_snapshot_pdf
from vanguard.presentation.shell import ShellWindow


def grab(win: ShellWindow, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pix = win.grab()
    pix.save(str(path), "PNG")
    print("saved", path, pix.width(), "x", pix.height())


def main() -> int:
    out = ROOT / "evidence" / "level-04" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)

    data = ROOT / ".screenshot-data-l04"
    if data.exists():
        import shutil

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

    # Financials -> Forecast (light)
    win.apply_theme("light")
    win.tabs.setCurrentIndex(3)
    app.processEvents()
    fin = win.financials_page
    for i in range(fin.subtabs.count()):
        if fin.subtabs.tabText(i) == "Forecast":
            fin.subtabs.setCurrentIndex(i)
            break
    fin.forecast_panel._reload()
    app.processEvents()
    grab(win, out / "01_forecast_light.png")

    # Valuation light
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == "Valuation":
            win.tabs.setCurrentIndex(i)
            break
    win.valuation_page._reload()
    app.processEvents()
    grab(win, out / "02_valuation_dcf_light.png")

    # Sensitivity sub-tab
    # Find sensitivity tab inside valuation
    for child in win.valuation_page.findChildren(__import__("PySide6.QtWidgets", fromlist=["QTabWidget"]).QTabWidget):
        for i in range(child.count()):
            if "Sensitivity" in child.tabText(i):
                child.setCurrentIndex(i)
                app.processEvents()
                grab(win, out / "03_valuation_sensitivity_light.png")
                break

    # Dark valuation
    win.apply_theme("dark")
    app.processEvents()
    grab(win, out / "04_valuation_dark.png")

    # Forecast dark
    win.tabs.setCurrentIndex(3)
    for i in range(fin.subtabs.count()):
        if fin.subtabs.tabText(i) == "Forecast":
            fin.subtabs.setCurrentIndex(i)
            break
    app.processEvents()
    grab(win, out / "05_forecast_dark.png")

    # Narrow
    win.apply_theme("light")
    win.resize(1024, 720)
    for i in range(win.tabs.count()):
        if win.tabs.tabText(i) == "Valuation":
            win.tabs.setCurrentIndex(i)
            break
    app.processEvents()
    grab(win, out / "06_valuation_narrow_1024.png")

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
                "ev": None if vb.result.enterprise_value is None else format(vb.result.enterprise_value, "f"),
                "vps": None if vb.result.value_per_share is None else format(vb.result.value_per_share, "f"),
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

    # Verify PDF page count
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    doc.load(str(pdf_path))
    print("pdf_pages", doc.pageCount())
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
