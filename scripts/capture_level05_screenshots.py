"""Capture Level 05 Banking screenshots (light, dark, narrow) and bank report PDF."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from vanguard.application.bank_stress import run_demo_stress_suite  # noqa: E402
from vanguard.application.bank_valuation import run_demo_bank_valuation  # noqa: E402
from vanguard.application.banking import build_bank_workspace  # noqa: E402
from vanguard.application.workspaces import open_or_create_workspace  # noqa: E402
from vanguard.infrastructure.bank_pdf import write_bank_report_pdf  # noqa: E402
from vanguard.infrastructure.db import connect  # noqa: E402
from vanguard.infrastructure.paths import AppPaths  # noqa: E402
from vanguard.infrastructure.repositories import companies_repo  # noqa: E402
from vanguard.presentation.shell import ShellWindow  # noqa: E402


def grab(win: ShellWindow, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pix = win.grab()
    pix.save(str(path), "PNG")
    print("saved", path, pix.width(), "x", pix.height())


def select_tab(tabs, text: str) -> None:
    for i in range(tabs.count()):
        if text in tabs.tabText(i):
            tabs.setCurrentIndex(i)
            return
    raise RuntimeError(f"tab {text!r} not found")


def check_buttons(win: ShellWindow) -> None:
    for btn in win.findChildren(QPushButton):
        if not btn.isVisible():
            continue
        need = btn.fontMetrics().horizontalAdvance(btn.text())
        if btn.width() < need:
            print("CLIPPED BUTTON", repr(btn.text()), btn.width(), "<", need)


def main() -> int:
    out = ROOT / "evidence" / "level-05" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    pdfcheck = ROOT / "evidence" / "level-05" / "pdfcheck"
    pdfcheck.mkdir(parents=True, exist_ok=True)
    reports = ROOT / "evidence" / "level-05" / "reports"
    reports.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication(sys.argv)

    data = ROOT / ".screenshot-data-l05"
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
        bank = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-BANK")
    finally:
        conn.close()
    win._on_issuer_selected(bank.id)
    app.processEvents()

    page = win.banking_page

    # Profile light
    win.apply_theme("light")
    select_tab(win.tabs, "Banking")
    page._reload()
    page.subtabs.setCurrentIndex(0)
    app.processEvents()
    grab(win, out / "01_banking_profile_light.png")

    # Stress light
    page._run_stress()
    app.processEvents()
    grab(win, out / "02_banking_stress_light.png")

    # Valuation (bank) light
    page._run_valuation()
    app.processEvents()
    grab(win, out / "03_banking_valuation_light.png")

    # Findings light
    page.subtabs.setCurrentIndex(2)
    app.processEvents()
    grab(win, out / "04_banking_findings_light.png")

    # Dark stress
    win.apply_theme("dark")
    page.subtabs.setCurrentIndex(1)
    app.processEvents()
    grab(win, out / "05_banking_stress_dark.png")

    # Dark valuation
    page.subtabs.setCurrentIndex(3)
    app.processEvents()
    grab(win, out / "06_banking_valuation_dark.png")

    # Narrow 1024 profile
    win.apply_theme("light")
    win.resize(1024, 720)
    page.subtabs.setCurrentIndex(0)
    app.processEvents()
    app.processEvents()
    grab(win, out / "07_banking_profile_narrow_1024.png")
    check_buttons(win)

    # Narrow stress
    page.subtabs.setCurrentIndex(1)
    app.processEvents()
    grab(win, out / "08_banking_stress_narrow_1024.png")
    check_buttons(win)

    # Valuation tab (corporate) showing bank FCFF block
    select_tab(win.tabs, "Valuation")
    win.valuation_page._reload()
    app.processEvents()
    grab(win, out / "09_valuation_tab_bank_fcff_blocked.png")

    # Narrow 1024 dark: profile and stress
    select_tab(win.tabs, "Banking")
    win.apply_theme("dark")
    page.subtabs.setCurrentIndex(0)
    app.processEvents()
    app.processEvents()
    grab(win, out / "10_banking_profile_narrow_dark_1024.png")
    page.subtabs.setCurrentIndex(1)
    app.processEvents()
    grab(win, out / "11_banking_stress_narrow_dark_1024.png")
    check_buttons(win)
    win.apply_theme("light")

    # Bank report PDF
    conn = connect(ws.db_path, create=False)
    try:
        workspace = build_bank_workspace(conn, bank.id, sample_mode=True)
        stress = run_demo_stress_suite(conn, bank.id, persist=False)
        valuation = run_demo_bank_valuation(conn, bank.id, persist=False)
        pdf_path = reports / "DEMO-BANK_bank_report.pdf"
        sha = write_bank_report_pdf(
            pdf_path, workspace, stress, valuation, title="DEMO-BANK Bank Report"
        )
        print("pdf", pdf_path, "sha", sha[:16])
        print(
            "stress_base_equity",
            stress.cases["Base"].closing_equity,
            "ddm",
            valuation.bundle.ddm.value_per_share if valuation.bundle.ddm else None,
            "ri",
            valuation.bundle.ri.value if valuation.bundle.ri else None,
        )
    finally:
        conn.close()

    # Render PDF pages for visual inspection
    subprocess.run(
        ["pdftoppm", "-png", "-r", "120", str(pdf_path), str(pdfcheck / "page")],
        check=True,
    )
    pages = sorted(pdfcheck.glob("page*.png"))
    print("pdf_pages", len(pages))
    for p in pages:
        print("render", p.name)

    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
