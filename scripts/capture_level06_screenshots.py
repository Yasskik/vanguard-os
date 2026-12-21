"""Capture Level 06 Credit screenshots (light, dark, narrow) and credit memo PDF."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from vanguard.application.credit import build_credit_workspace  # noqa: E402
from vanguard.application.workspaces import open_or_create_workspace  # noqa: E402
from vanguard.infrastructure.credit_pdf import write_credit_memo_pdf  # noqa: E402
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
        if tabs.tabText(i) == text:
            tabs.setCurrentIndex(i)
            return
    raise RuntimeError(f"tab {text!r} not found")


def check_buttons(win: ShellWindow) -> None:
    for btn in win.findChildren(QPushButton):
        if not btn.isVisible():
            continue
        need = btn.fontMetrics().horizontalAdvance(btn.text())
        if btn.width() + 1 < need:
            print("CLIPPED BUTTON", repr(btn.text()), btn.width(), "<", need)


def main() -> int:
    out = ROOT / "evidence" / "level-06" / "screenshots"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    pdfcheck = ROOT / "evidence" / "level-06" / "pdfcheck"
    if pdfcheck.exists():
        shutil.rmtree(pdfcheck)
    pdfcheck.mkdir(parents=True)
    reports = ROOT / "evidence" / "level-06" / "reports"
    reports.mkdir(parents=True, exist_ok=True)

    app = QApplication.instance() or QApplication(sys.argv)

    data = ROOT / ".screenshot-data-l06"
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
        bundle = build_credit_workspace(conn, corp.id)
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    app.processEvents()

    select_tab(win.tabs, "Credit")
    app.processEvents()
    page = win.credit_page

    # Sub-views light
    for idx, name in enumerate(["Dossier", "Schedule", "Coverage", "Scenarios", "Memo"]):
        page.tabs.setCurrentIndex(idx)
        app.processEvents()
        grab(win, out / f"0{idx + 1}_credit_{name.lower()}_light.png")
        check_buttons(win)

    # Adverse
    page._set_case("Adverse")
    app.processEvents()
    page.tabs.setCurrentIndex(3)
    app.processEvents()
    grab(win, out / "06_credit_adverse_scenarios_light.png")

    # Dark
    win.apply_theme("dark")
    app.processEvents()
    page._set_case("Base")
    app.processEvents()
    for idx, name in enumerate(["Dossier", "Schedule", "Coverage"]):
        page.tabs.setCurrentIndex(idx)
        app.processEvents()
        grab(win, out / f"1{idx}_credit_{name.lower()}_dark.png")

    # Narrow 1024
    win.apply_theme("light")
    win.resize(1024, 768)
    app.processEvents()
    page.tabs.setCurrentIndex(1)
    app.processEvents()
    grab(win, out / "20_credit_schedule_narrow_1024.png")
    check_buttons(win)
    page.tabs.setCurrentIndex(2)
    app.processEvents()
    grab(win, out / "21_credit_coverage_narrow_1024.png")

    # Dark narrow
    win.apply_theme("dark")
    app.processEvents()
    grab(win, out / "22_credit_coverage_narrow_1024_dark.png")

    # Memo PDF
    pdf = reports / "DEMO-CORP_credit_memo.pdf"
    write_credit_memo_pdf(pdf, bundle, owner_verdict="Educational demo — owner judgment pending.")
    print("pdf", pdf, pdf.stat().st_size)
    subprocess.run(
        ["pdftoppm", "-r", "110", "-png", str(pdf), str(pdfcheck / "page")],
        check=True,
    )
    print("pdf pages", sorted(pdfcheck.glob("page-*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
