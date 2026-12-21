"""Actual Qt screenshots and synthetic report; no private workspace."""

import tempfile
from contextlib import closing
from pathlib import Path

from PySide6.QtWidgets import QApplication

from vanguard.application import portfolio as svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.portfolio_pdf import write_portfolio_pdf
from vanguard.infrastructure.repositories import portfolio_repo
from vanguard.presentation.shell import ShellWindow


def main():
    out = Path(__file__).resolve().parents[1] / "evidence" / "level-08"
    screenshots = out / "screenshots"
    screenshots.mkdir(parents=True, exist_ok=True)
    reports = out / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        paths = AppPaths(data_root=Path(tmp) / "data", config_root=Path(tmp) / "config")
        ws = open_or_create_workspace(paths, "demo")
        win = ShellWindow(paths, ws)
        win.show()
        page = win.portfolio_page

        def grab(name, tab, theme, w=1440, h=900):
            win.resize(w, h)
            win.apply_theme(theme)
            win.tabs.setCurrentIndex(
                next(i for i in range(win.tabs.count()) if win.tabs.tabText(i) == "Portfolio")
            )
            page.tabs.setCurrentIndex(
                next(i for i in range(page.tabs.count()) if page.tabs.tabText(i) == tab)
            )
            app.processEvents()
            pix = win.grab()
            assert pix.save(str(screenshots / (name + ".png")))
            print(name, pix.width(), pix.height())

        grab("01_overview_light", "Overview", "light")
        grab("02_ledger_dark", "Ledger", "dark")
        grab("03_reconciliation_light", "Reconcile", "light")
        grab("04_performance_dark", "Performance", "dark")
        grab("05_risk_light", "Risk", "light")
        page.chart_kind.setCurrentIndex(1)
        grab("06_nav_narrow", "Overview", "light", 1024, 768)
        with closing(connect(ws.db_path, create=False)) as conn, transaction(conn):
            p = portfolio_repo.list_portfolios(conn)[0]
            snap = svc.freeze_report(conn, p, "2025-12-27", "2025-12-30")
        write_portfolio_pdf(reports / "synthetic_portfolio.pdf", snap)
        svc.write_snapshot_json(reports / "synthetic_portfolio.json", snap)
        svc.write_snapshot_csv(reports / "synthetic_portfolio.csv", snap)
        page.refresh()
        grab("07_reports_dark", "Reports", "dark")
        win.close()


if __name__ == "__main__":
    main()
