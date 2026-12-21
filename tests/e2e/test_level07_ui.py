from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import ShellWindow


def test_market_macro_tabs_and_charts(tmp_path):
    app = QApplication.instance() or QApplication([])
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    win = ShellWindow(paths, ws)
    win.resize(1440, 900)
    win.show()
    app.processEvents()
    names = [win.tabs.tabText(i) for i in range(win.tabs.count())]
    assert "Screener" in names and "Macro" in names
    win.tabs.setCurrentIndex(names.index("Screener"))
    page = win.screener_page
    page.model.setCurrentIndex(page.model.findData("corporate"))
    page.refresh()
    assert page.result_screen is not None
    assert len(page.result_screen.eligible_ids) == 1
    assert page.chart.chart().series()
    page.inspect(0, 9)
    assert "MARKET.PE" in win.frm_metric.text()
    win.tabs.setCurrentIndex(names.index("Macro"))
    macro = win.macro_page
    macro.refresh_records()
    assert macro.table.rowCount() >= 1
    assert macro.chart.chart().series()
    win.apply_theme("dark")
    app.processEvents()
    assert not win.grab().isNull()
    win.close()
