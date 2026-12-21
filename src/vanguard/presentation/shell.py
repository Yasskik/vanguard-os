"""Main application shell: tabs, context bar, panels, theme, keyboard navigation."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.health import HealthReport, build_health
from vanguard.application.workspaces import Workspace, open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings, save_settings
from vanguard.presentation.overview import OverviewPage
from vanguard.presentation.theme import stylesheet

TABS: list[tuple[str, bool]] = [
    ("Overview", True),
    ("Companies", False),
    ("Data Desk", False),
    ("Financials", False),
    ("Banking", False),
    ("Valuation", False),
    ("Credit", False),
    ("Screener", False),
    ("Portfolio", False),
    ("Macro", False),
    ("Research", False),
    ("Academy", False),
    ("Settings & Data", False),
]


def load_fonts() -> dict[str, str]:
    here = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    loaded: dict[str, str] = {}
    for f in sorted(here.glob("*.ttf")):
        fid = QtGui.QFontDatabase.addApplicationFont(str(f))
        if fid >= 0:
            families = QtGui.QFontDatabase.applicationFontFamilies(fid)
            if families:
                loaded[f.name] = families[0]
    return loaded


class PlannedPage(QtWidgets.QWidget):
    def __init__(self, name: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        title = QtWidgets.QLabel(f"{name} (Planned)")
        title.setObjectName("sectionTitle")
        body = QtWidgets.QLabel(
            f"The {name} module is planned for a later level. "
            "It is labelled Planned so it is never mistaken for a finished feature."
        )
        body.setWordWrap(True)
        body.setObjectName("muted")
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addStretch(1)


class ShellWindow(QtWidgets.QMainWindow):
    def __init__(self, paths: AppPaths, workspace: Workspace) -> None:
        super().__init__()
        self.paths = paths
        self.workspace = workspace
        self.fonts = load_fonts()
        self.setWindowTitle("VANGUARD OS")
        self.resize(1366, 768)
        self.setMinimumSize(1100, 640)

        settings = load_settings(paths.settings_file())
        self.theme_name = str(settings.get("theme", "light"))

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Header
        header = QtWidgets.QHBoxLayout()
        self.wordmark = QtWidgets.QLabel("VANGUARD OS")
        self.wordmark.setObjectName("wordmark")
        self.descriptor = QtWidgets.QLabel("Financial Research Workstation")
        self.descriptor.setObjectName("descriptor")
        self.sample_badge = QtWidgets.QLabel("SAMPLE MODE")
        self.sample_badge.setObjectName("sampleBadge")
        self.sample_badge.setVisible(workspace.sample_mode)
        self.theme_btn = QtWidgets.QPushButton()
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.workspace_combo = QtWidgets.QComboBox()
        self.workspace_combo.addItem("Real workspace", "real")
        self.workspace_combo.addItem("Demo workspace", "demo")
        idx = 1 if workspace.kind == "demo" else 0
        self.workspace_combo.setCurrentIndex(idx)
        self.workspace_combo.currentIndexChanged.connect(self._workspace_changed)
        header.addWidget(self.wordmark)
        header.addWidget(self.descriptor)
        header.addStretch(1)
        header.addWidget(self.sample_badge)
        header.addWidget(QtWidgets.QLabel("Workspace:"))
        header.addWidget(self.workspace_combo)
        header.addWidget(self.theme_btn)
        root.addLayout(header)

        # Context bar
        self.context_bar = QtWidgets.QFrame()
        self.context_bar.setObjectName("contextBar")
        ctx = QtWidgets.QHBoxLayout(self.context_bar)
        ctx.setContentsMargins(8, 4, 8, 4)
        self.ctx_workspace = QtWidgets.QLabel()
        self.ctx_company = QtWidgets.QLabel("Company: None selected")
        self.ctx_period = QtWidgets.QLabel("Period: None selected")
        self.ctx_currency = QtWidgets.QLabel("Currency: None selected")
        self.ctx_status = QtWidgets.QLabel("Status: —")
        for w in (
            self.ctx_workspace,
            self.ctx_company,
            self.ctx_period,
            self.ctx_currency,
            self.ctx_status,
        ):
            ctx.addWidget(w)
        ctx.addStretch(1)
        root.addWidget(self.context_bar)

        # Search placeholder
        search_row = QtWidgets.QHBoxLayout()
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search (Planned)")
        self.search.setClearButtonEnabled(True)
        self.search.setMaxLength(0)  # accept input but feature is Planned
        self.search.setMaxLength(200)
        self.search.setToolTip("Global search is Planned for a later level.")
        search_row.addWidget(self.search)
        root.addLayout(search_row)

        # Splitter: left | tabs | right
        self.splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.left_panel = QtWidgets.QListWidget()
        self.left_panel.addItem("Universe (Planned)")
        self.left_panel.addItem("Watchlist (Planned)")
        self.left_panel.setMinimumWidth(160)
        self.left_panel.setMaximumWidth(280)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setDocumentMode(True)
        self.overview = OverviewPage()
        self.tabs.addTab(self.overview, "Overview")
        for name, implemented in TABS[1:]:
            label = name if implemented else f"{name} (Planned)"
            self.tabs.addTab(PlannedPage(name), label)

        self.right_panel = QtWidgets.QPlainTextEdit()
        self.right_panel.setReadOnly(True)
        self.right_panel.setPlainText(
            "Inspector\n\nSource and formula details appear here in later levels."
        )
        self.right_panel.setMinimumWidth(180)
        self.right_panel.setMaximumWidth(360)

        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(self.right_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([200, 900, 240])
        root.addWidget(self.splitter, 1)

        # Status
        status = QtWidgets.QFrame()
        status.setObjectName("statusBarFrame")
        sl = QtWidgets.QHBoxLayout(status)
        sl.setContentsMargins(8, 4, 8, 4)
        self.status_offline = QtWidgets.QLabel("Offline")
        self.status_backup = QtWidgets.QLabel("Backup: —")
        self.status_msg = QtWidgets.QLabel("")
        self.status_msg.setObjectName("muted")
        sl.addWidget(self.status_offline)
        sl.addWidget(self.status_backup)
        sl.addStretch(1)
        sl.addWidget(self.status_msg)
        root.addWidget(status)

        self._collapse_left = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+["), self)
        self._collapse_left.activated.connect(lambda: self._toggle_panel("left"))
        self._collapse_right = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+]"), self)
        self._collapse_right.activated.connect(lambda: self._toggle_panel("right"))
        self._next_tab = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Tab"), self)
        self._next_tab.activated.connect(lambda: self._cycle_tab(1))
        self._prev_tab = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Shift+Tab"), self)
        self._prev_tab.activated.connect(lambda: self._cycle_tab(-1))
        self._focus_search = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+K"), self)
        self._focus_search.activated.connect(self.search.setFocus)

        self.apply_theme(self.theme_name)
        self.refresh()

    def apply_theme(self, name: str) -> None:
        if name not in {"light", "dark"}:
            name = "light"
        self.theme_name = name
        app = QtWidgets.QApplication.instance()
        if isinstance(app, QtWidgets.QApplication):
            app.setStyleSheet(stylesheet(name))
            if "Inter" in self.fonts.values():
                app.setFont(QtGui.QFont("Inter", 10))
        self.theme_btn.setText(
            "Switch to dark theme" if name == "light" else "Switch to light theme"
        )
        save_settings(
            self.paths.settings_file(), {"theme": name, "last_workspace": self.workspace.kind}
        )

    def toggle_theme(self) -> None:
        self.apply_theme("dark" if self.theme_name == "light" else "light")

    def refresh(self) -> None:
        self.sample_badge.setVisible(self.workspace.sample_mode)
        self.ctx_workspace.setText(f"Workspace: {self.workspace.kind}")
        report = build_health(self.paths, self.workspace)
        self.overview.show_report(self.workspace, report)
        self.status_backup.setText(f"Backup: {report.last_backup or 'No backup yet'}")
        self.status_msg.setText(f"schema {report.schema_version} · integrity {report.integrity}")
        self.right_panel.setPlainText(
            "Inspector\n\n"
            f"Workspace: {report.kind}\n"
            f"Id: {report.workspace_id}\n"
            f"Schema: {report.schema_version}\n"
            f"Integrity: {report.integrity}\n"
            f"Foreign keys: {report.foreign_keys}\n"
        )

    def _workspace_changed(self, _index: int) -> None:
        kind = str(self.workspace_combo.currentData())
        if kind == self.workspace.kind:
            return
        self.workspace = open_or_create_workspace(self.paths, kind)
        save_settings(
            self.paths.settings_file(),
            {"theme": self.theme_name, "last_workspace": kind},
        )
        self.refresh()

    def _toggle_panel(self, which: str) -> None:
        sizes = self.splitter.sizes()
        if which == "left":
            sizes[0] = 0 if sizes[0] > 0 else 200
        else:
            sizes[2] = 0 if sizes[2] > 0 else 240
        sizes[1] = max(sizes[1], 400)
        self.splitter.setSizes(sizes)

    def _cycle_tab(self, delta: int) -> None:
        n = self.tabs.count()
        self.tabs.setCurrentIndex((self.tabs.currentIndex() + delta) % n)

    def health_report(self) -> HealthReport:
        return build_health(self.paths, self.workspace)
