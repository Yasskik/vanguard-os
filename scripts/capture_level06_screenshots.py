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
from vanguard.infrastructure.repositories import companies_repo, credit_repo  # noqa: E402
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
        assert bundle.dossier is not None
        credit_repo.set_owner_verdict(
            conn, bundle.dossier.id, "Educational demo — owner judgment pending."
        )
        conn.commit()
        bundle = build_credit_workspace(conn, corp.id)
    finally:
        conn.close()
    win._on_issuer_selected(corp.id)
    app.processEvents()

    select_tab(win.tabs, "Credit")
    app.processEvents()
    page = win.credit_page

    # Sub-views light (Dossier Schedule Coverage Metrics Charts Scenarios Memo)
    names = ["Dossier", "Schedule", "Coverage", "Metrics", "Charts", "Scenarios", "Memo"]
    for idx, name in enumerate(names):
        page.tabs.setCurrentIndex(idx)
        app.processEvents()
        grab(win, out / f"0{idx + 1}_credit_{name.lower()}_light.png")
        check_buttons(win)

    # Chart variants
    page.tabs.setCurrentIndex(4)
    app.processEvents()
    for ci, cname in enumerate(["balance", "maturities", "dscr", "cash_vs_ds"]):
        page.charts_panel.combo.setCurrentIndex(ci)
        app.processEvents()
        grab(win, out / f"08_credit_chart_{cname}_light.png")

    # Adverse / Favorable / Custom
    page._set_case("Adverse")
    app.processEvents()
    page.tabs.setCurrentIndex(5)
    app.processEvents()
    grab(win, out / "09_credit_adverse_scenarios_light.png")

    page._set_case("Favorable")
    app.processEvents()
    page.tabs.setCurrentIndex(5)
    app.processEvents()
    grab(win, out / "10_credit_favorable_scenarios_light.png")

    page._custom_factor = __import__("decimal").Decimal("1.1")
    page._set_case("Custom")
    app.processEvents()
    page.tabs.setCurrentIndex(5)
    app.processEvents()
    grab(win, out / "11_credit_custom_scenarios_light.png")

    # Dark
    win.apply_theme("dark")
    app.processEvents()
    page._set_case("Base")
    app.processEvents()
    for idx, name in enumerate(["Dossier", "Schedule", "Coverage", "Charts", "Metrics"]):
        page.tabs.setCurrentIndex(
            ["Dossier", "Schedule", "Coverage", "Metrics", "Charts", "Scenarios", "Memo"].index(
                name
            )
        )
        app.processEvents()
        if name == "Charts":
            page.charts_panel.combo.setCurrentIndex(0)
            app.processEvents()
        grab(win, out / f"2{idx}_credit_{name.lower()}_dark.png")

    # Narrow 1024
    win.apply_theme("light")
    win.resize(1024, 768)
    app.processEvents()
    for idx, name in enumerate(["Schedule", "Coverage", "Charts", "Metrics", "Memo"]):
        page.tabs.setCurrentIndex(names.index(name))
        app.processEvents()
        if name == "Charts":
            page.charts_panel.combo.setCurrentIndex(3)
            app.processEvents()
        grab(win, out / f"3{idx}_credit_{name.lower()}_narrow_1024.png")
        check_buttons(win)

    # Dark narrow charts + coverage
    win.apply_theme("dark")
    app.processEvents()
    page.tabs.setCurrentIndex(names.index("Coverage"))
    app.processEvents()
    grab(win, out / "40_credit_coverage_narrow_1024_dark.png")
    page.tabs.setCurrentIndex(names.index("Charts"))
    page.charts_panel.combo.setCurrentIndex(2)
    app.processEvents()
    grab(win, out / "41_credit_charts_narrow_1024_dark.png")

    # All four charts at 1024x768, light and dark, scroll reset to top.
    chart_names = ["balance", "maturities", "dscr", "cash_vs_ds"]
    for theme in ("light", "dark"):
        win.apply_theme(theme)
        app.processEvents()
        page.tabs.setCurrentIndex(names.index("Charts"))
        for ci, cname in enumerate(chart_names):
            page.charts_panel.combo.setCurrentIndex(ci)
            page._scroll.verticalScrollBar().setValue(0)
            app.processEvents()
            vb = page._scroll.verticalScrollBar()
            view = page.charts_panel.view
            bottom = view.mapTo(win, view.rect().bottomLeft()).y()
            vp = page._scroll.viewport()
            vp_bottom = vp.mapTo(win, vp.rect().bottomLeft()).y()
            meta = page.charts_panel.meta
            meta_bottom = meta.mapTo(win, meta.rect().bottomLeft()).y()
            status = "FIT" if vb.maximum() == 0 and meta_bottom <= vp_bottom else "CLIPPED"
            print(
                f"narrow {theme} chart {cname}: view_h={view.height()} "
                f"view_bottom={bottom} meta_bottom={meta_bottom} "
                f"viewport_bottom={vp_bottom} scroll_max={vb.maximum()} {status}"
            )
            grab(
                win,
                out
                / f"4{2 if theme == 'light' else 3}_credit_chart_{cname}_narrow_1024_{theme}.png",
            )

    # Open edit dialog briefly for form screenshot (accept cancel)
    from vanguard.presentation.credit_dialogs import DossierFacilityDialog

    win.apply_theme("light")
    win.resize(1440, 900)
    app.processEvents()
    page.tabs.setCurrentIndex(0)
    app.processEvents()
    dlg = DossierFacilityDialog(page, dossier=page._bundle.dossier, facility=page._bundle.facility)
    dlg.show()
    app.processEvents()
    grab(win, out / "50_credit_edit_form_light.png")
    dlg.reject()
    app.processEvents()

    # Memo PDF
    pdf = reports / "DEMO-CORP_credit_memo.pdf"
    write_credit_memo_pdf(pdf, bundle, owner_verdict="Educational demo — owner judgment pending.")
    # Also write xlsx into evidence reports
    from vanguard.application.credit import export_credit_trace_csv, export_credit_trace_xlsx

    export_credit_trace_csv(reports / "DEMO-CORP_credit_memo.csv", bundle)
    export_credit_trace_xlsx(reports / "DEMO-CORP_credit_memo.xlsx", bundle)
    print("pdf", pdf, pdf.stat().st_size)
    subprocess.run(
        ["pdftoppm", "-r", "110", "-png", str(pdf), str(pdfcheck / "page")],
        check=True,
    )
    print("pdf pages", sorted(pdfcheck.glob("page-*.png")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
