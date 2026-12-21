"""Actual Qt captures and a frozen, synthetic report from Level 09."""

import tempfile
from contextlib import closing
from pathlib import Path

from PySide6.QtWidgets import QApplication

from vanguard.application import portfolio as pf
from vanguard.application import research as svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.research import EvidenceRef, ThesisInput
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import portfolio_repo
from vanguard.presentation.shell import ShellWindow


def main():
    out = Path(__file__).resolve().parents[1] / "evidence" / "level-09"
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

        def grab(name, tab, theme, w=1440, h=900):
            win.resize(w, h)
            win.apply_theme(theme)
            win.tabs.setCurrentIndex(
                next(i for i in range(win.tabs.count()) if win.tabs.tabText(i) == tab)
            )
            app.processEvents()
            pix = win.grab()
            assert pix.save(str(screenshots / (name + ".png")))
            print(name, pix.width(), pix.height())

        grab("01_command_center_light", "Overview", "light")
        with closing(connect(ws.db_path, create=False)) as conn, transaction(conn):
            p = portfolio_repo.list_portfolios(conn)[0]
            snap = pf.freeze_report(conn, p, "2025-12-27", "2025-12-30")
            inp = ThesisInput(
                "portfolio",
                p.id,
                "Synthetic portfolio review",
                "Demo analyst",
                "2025-12-30",
                "2026-01-30",
                "The sample portfolio ends with complete NAV of 2329 XTS. This is a synthetic educational calculation, not actual market performance.",
                section1="Single cash equity and cash; weighted-average cost basis.",
                section2="Contribution of 2000 XTS; NAV of 2329 XTS; exact time-weighted return 16.45%.",
                section3="Risk and monthly returns remain unavailable where marks are incomplete.",
                conclusion="No view; synthetic example only.",
                limitations="Sparse marks and no daily return index. All data are synthetic.",
                triggers="Recheck on any new mark, transaction, or corrected source.",
                evidence=(
                    EvidenceRef("portfolio", snap.id, "For", "Frozen ledger and dated marks"),
                ),
            )
            v = svc.save_version(conn, inp, draft=False)
            svc.freeze_artifacts(conn, v)
            target = svc.export_bundle(conn, v, reports)
            print("exported", target.name)
        page = win.thesis_page
        page.refresh_history()
        page.load_version(v.id)
        page.tabs.setCurrentIndex(0)
        grab("02_research_author_dark", "Research", "dark")
        page.tabs.setCurrentIndex(1)
        grab("03_evidence_light", "Research", "light")
        page.tabs.setCurrentIndex(2)
        grab("04_review_dark", "Research", "dark")
        grab("05_academy_light", "Academy", "light")
        win.academy_page.path.setCurrentIndex(7)
        grab("06_academy_narrow", "Academy", "dark", 1024, 768)
        win.close()


if __name__ == "__main__":
    main()
