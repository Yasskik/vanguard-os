"""Offscreen demonstration screenshots from the actual Level 07 desktop."""

import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.presentation.shell import ShellWindow


def main():
    out = Path(__file__).resolve().parents[1] / "evidence" / "level-07" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        paths = AppPaths(data_root=Path(tmp) / "data", config_root=Path(tmp) / "config")
        ws = open_or_create_workspace(paths, "demo")
        win = ShellWindow(paths, ws)
        win.show()

        def grab(name, tab, theme, width, height):
            win.resize(width, height)
            win.apply_theme(theme)
            win.tabs.setCurrentIndex(
                next(i for i in range(win.tabs.count()) if win.tabs.tabText(i) == tab)
            )
            app.processEvents()
            pix = win.grab()
            assert pix.save(str(out / (name + ".png")))
            print(name, pix.width(), pix.height())

        grab("01_mixed_screen_light", "Screener", "light", 1440, 900)
        page = win.screener_page
        page.model.setCurrentIndex(page.model.findData("corporate"))
        page.refresh()
        page.inspect(0, 9)
        grab("02_corporate_peer_dark", "Screener", "dark", 1440, 900)
        page.chart_kind.setCurrentIndex(1)
        grab("03_scatter_narrow", "Screener", "light", 1024, 768)
        win.macro_page.refresh_records()
        grab("04_macro_light", "Macro", "light", 1440, 900)
        grab("05_macro_dark_narrow", "Macro", "dark", 1024, 768)
        win.close()


if __name__ == "__main__":
    main()
