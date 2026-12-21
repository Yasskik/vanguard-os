from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import ShellWindow


def test_portfolio_live_demo_and_formula_inspection(tmp_path):
    app = QApplication.instance() or QApplication([])
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    app.processEvents()
    names = [win.tabs.tabText(i) for i in range(win.tabs.count())]
    assert "Portfolio" in names and "Portfolio (Planned)" not in names
    win.tabs.setCurrentIndex(names.index("Portfolio"))
    app.processEvents()
    page = win.portfolio_page
    assert page.val and page.val.nav.value == 2329
    assert page.metric_labels["PF.NAV"].text() == "2,329.00"
    assert page.holdings.rowCount() == 1 and page.events.rowCount() == 4
    page.inspect_holding(0, 0)
    assert "PF.WAC" in win.frm_metric.text()
    assert page.chart.chart().series()
    page.chart_kind.setCurrentIndex(1)
    app.processEvents()
    assert page.chart.chart().series()
    assert page.reconciliation.rowCount() == 2
    win.apply_theme("dark")
    app.processEvents()
    assert not win.grab().isNull()
    win.close()
