from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import ShellWindow


def test_integrated_dashboard_research_academy(tmp_path):
    app = QApplication.instance() or QApplication([])
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    app.processEvents()
    names = [win.tabs.tabText(i) for i in range(win.tabs.count())]
    assert "Research" in names and "Academy" in names
    cc = win.overview.command_center
    assert cc.result and cc.result.portfolio.nav == 2329
    cc.open_portfolio()
    assert win.tabs.tabText(win.tabs.currentIndex()) == "Portfolio"
    win.tabs.setCurrentIndex(names.index("Research"))
    page = win.thesis_page
    page.fields["title"].setText("Synthetic research draft")
    page.sections["thesis"].setPlainText("This is an isolated demo")
    page.fields["coverage_date"].setText("2026-12-21")
    page.fields["review_date"].setText("2027-01-21")
    page.save(True)
    assert page.current and page.current.status == "Draft"
    assert page.history.count() == 1
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog

    opened = []

    def dismiss():
        dlg = app.activeModalWidget()
        if isinstance(dlg, QDialog):
            opened.append(dlg.windowTitle())
            dlg.accept()

    QTimer.singleShot(100, dismiss)
    page.pdf_preview()
    assert opened == ["Draft research PDF preview (not saved)"]
    win.tabs.setCurrentIndex(names.index("Academy"))
    academy = win.academy_page
    assert academy.table.rowCount() == 45
    academy.search.setText("ROE")
    assert academy.table.rowCount() >= 1
    win.apply_theme("dark")
    app.processEvents()
    assert not win.grab().isNull()
    win.close()
