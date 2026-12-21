"""Main application shell: tabs, context bar, panels, theme, keyboard navigation.

Visual identity: Direction A "Private Bank" (chosen by the owner on 21 Dec 2026).
"""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import QSize, Qt

from vanguard.application.health import HealthReport, build_health
from vanguard.application.workspaces import Workspace, open_or_create_workspace
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.settings import load_settings, save_settings
from vanguard.presentation.overview import OverviewPage
from vanguard.presentation.theme import accent_for, stylesheet, tokens_for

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

PLANNED_SUFFIX = " (Planned)"
UI_FAMILIES = ["Inter", "IBM Plex Sans Arabic"]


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


def _vline(name: str, height: int) -> QtWidgets.QFrame:
    line = QtWidgets.QFrame()
    line.setObjectName(name)
    line.setFixedSize(1, height)
    return line


def _hline(name: str, height: int) -> QtWidgets.QFrame:
    line = QtWidgets.QFrame()
    line.setObjectName(name)
    line.setFixedHeight(height)
    return line


class PrivateBankTabBar(QtWidgets.QTabBar):
    """Tab strip drawn to the Private Bank mockup.

    Planned tabs keep their full accessible text ("Companies (Planned)") but are drawn as
    the module name plus a small outlined PLANNED tag, in muted colours.
    """

    PAD_X = 14
    GAP = 7
    TAG_PAD_X = 5

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme_name = "light"
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setUsesScrollButtons(True)
        self.setElideMode(Qt.TextElideMode.ElideNone)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_theme(self, name: str) -> None:
        self.theme_name = name
        self.update()

    def _fonts(self) -> tuple[QtGui.QFont, QtGui.QFont, QtGui.QFont]:
        base = QtGui.QFont(self.font())
        base.setFamilies(UI_FAMILIES)
        base.setPixelSize(14)
        base.setWeight(QtGui.QFont.Weight.Normal)
        base.setLetterSpacing(QtGui.QFont.SpacingType.AbsoluteSpacing, 0)
        active = QtGui.QFont(base)
        active.setWeight(QtGui.QFont.Weight.Bold)
        tag = QtGui.QFont(base)
        tag.setPixelSize(10)
        tag.setWeight(QtGui.QFont.Weight.DemiBold)
        tag.setLetterSpacing(QtGui.QFont.SpacingType.AbsoluteSpacing, 0.8)
        return base, active, tag

    @staticmethod
    def _split(text: str) -> tuple[str, bool]:
        if text.endswith(PLANNED_SUFFIX):
            return text[: -len(PLANNED_SUFFIX)], True
        return text, False

    def tabSizeHint(self, index: int) -> QSize:
        _base, active, tag = self._fonts()
        name, planned = self._split(self.tabText(index))
        width = 2 * self.PAD_X + QtGui.QFontMetrics(active).horizontalAdvance(name)
        if planned:
            width += self.GAP + QtGui.QFontMetrics(tag).horizontalAdvance("PLANNED")
            width += 2 * self.TAG_PAD_X + 2
        return QSize(width, 46)

    def minimumTabSizeHint(self, index: int) -> QSize:
        return self.tabSizeHint(index)

    def _visible_span(self) -> tuple[int, int]:
        """Horizontal span of the tab area not covered by the scroll buttons."""
        left, right = 0, self.width()
        for b in self.findChildren(QtWidgets.QToolButton):
            if b.isVisible() and b.objectName() in ("ScrollLeftButton", "ScrollRightButton"):
                right = min(right, b.x())
        # When scrolled, a sliver of the previous tab can show at the left edge.
        first = self.tabRect(0)
        if first.isValid() and first.left() < 0:
            for i in range(self.count()):
                r = self.tabRect(i)
                if r.right() >= 0:
                    if r.left() < 0:
                        left = r.right() + 1
                    break
        return left, right

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        t = tokens_for(self.theme_name)
        accent = accent_for(self.theme_name)
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, False)
        p.fillRect(self.rect(), QtGui.QColor(t["surface"]))
        p.fillRect(0, self.height() - 1, self.width(), 1, QtGui.QColor(t["rule"]))
        current = self.currentIndex()
        base, active, tag = self._fonts()
        left_edge, right_edge = self._visible_span()
        p.setClipRect(QtCore.QRect(left_edge, 0, max(0, right_edge - left_edge), self.height()))
        for i in range(self.count()):
            rect = self.tabRect(i)
            if not rect.isValid() or not event.rect().intersects(rect):
                continue
            if rect.left() < left_edge or rect.right() >= right_edge:
                continue  # partially scrolled out: do not show a cut-off tab
            name, planned = self._split(self.tabText(i))
            selected = i == current
            font = active if selected else base
            if selected:
                colour = accent
            elif planned:
                colour = t["planned_text"]
            else:
                colour = t["text"]
            p.setFont(font)
            p.setPen(QtGui.QColor(colour))
            fm = QtGui.QFontMetrics(font)
            x = rect.left() + self.PAD_X
            text_rect = QtCore.QRect(x, rect.top(), fm.horizontalAdvance(name) + 2, rect.height())
            p.drawText(
                text_rect,
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                name,
            )
            if planned:
                tfm = QtGui.QFontMetrics(tag)
                tw = tfm.horizontalAdvance("PLANNED") + 2 * self.TAG_PAD_X + 2
                th = tfm.height() + 2
                tx = x + fm.horizontalAdvance(name) + self.GAP
                ty = rect.top() + (rect.height() - th) // 2
                p.setFont(tag)
                p.setPen(QtGui.QPen(QtGui.QColor(t["planned_border"]), 1))
                p.setBrush(QtGui.QColor(t["planned_bg"]))
                p.drawRect(tx, ty, tw, th)
                p.setPen(QtGui.QColor(t["planned_text"]))
                p.drawText(
                    QtCore.QRect(tx, ty, tw, th),
                    int(Qt.AlignmentFlag.AlignCenter),
                    "PLANNED",
                )
            if selected:
                p.fillRect(rect.left(), rect.bottom() - 2, rect.width(), 3, QtGui.QColor(accent))
            if self.hasFocus() and selected:
                p.setPen(QtGui.QPen(QtGui.QColor(accent), 1, Qt.PenStyle.DotLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(rect.adjusted(3, 4, -4, -6))
        p.end()


class PlannedNavDelegate(QtWidgets.QStyledItemDelegate):
    """Draws left-panel entries as 'Universe ... PLANNED' with the tag inside the visible row."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme_name = "light"

    def paint(
        self,
        painter: QtGui.QPainter,
        option: QtWidgets.QStyleOptionViewItem,
        index: QtCore.QModelIndex | QtCore.QPersistentModelIndex,
    ) -> None:
        t = tokens_for(self.theme_name)
        view = self.parent()
        width = (
            view.viewport().width()
            if isinstance(view, QtWidgets.QAbstractItemView)
            else option.rect.width()
        )
        rect = QtCore.QRect(option.rect.left(), option.rect.top(), width, option.rect.height())
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        name = text.removesuffix(PLANNED_SUFFIX)
        painter.save()
        painter.fillRect(rect, QtGui.QColor(t["surface"]))
        font = QtGui.QFont(option.font)
        font.setFamilies(UI_FAMILIES)
        font.setPixelSize(15)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(t["text"]))
        painter.drawText(
            rect.adjusted(4, 0, 0, 0),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name,
        )
        tag_font = QtGui.QFont(font)
        tag_font.setPixelSize(11)
        tag_font.setWeight(QtGui.QFont.Weight.DemiBold)
        tag_font.setLetterSpacing(QtGui.QFont.SpacingType.AbsoluteSpacing, 0.8)
        tfm = QtGui.QFontMetrics(tag_font)
        tw = tfm.horizontalAdvance("PLANNED") + 14
        th = tfm.height() + 3
        tag_rect = QtCore.QRect(
            rect.right() - tw - 3, rect.top() + (rect.height() - th) // 2, tw, th
        )
        painter.setFont(tag_font)
        painter.setPen(QtGui.QPen(QtGui.QColor(t["planned_border"]), 1))
        painter.setBrush(QtGui.QColor(t["planned_bg"]))
        painter.drawRect(tag_rect)
        painter.setPen(QtGui.QColor(t["planned_text"]))
        painter.drawText(tag_rect, int(Qt.AlignmentFlag.AlignCenter), "PLANNED")
        painter.setPen(QtGui.QColor(t["rule_soft"]))
        painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())
        painter.restore()


class PlannedPage(QtWidgets.QWidget):
    def __init__(self, name: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("plannedPage")
        title = QtWidgets.QLabel(f"{name} (Planned)")
        title.setObjectName("plannedTitle")
        body = QtWidgets.QLabel(
            f"The {name} module is planned for a later level. "
            "It is labelled Planned so it is never mistaken for a finished feature."
        )
        body.setWordWrap(True)
        body.setObjectName("muted")
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.addWidget(title)
        layout.addWidget(_hline("headRule", 1))
        layout.addSpacing(8)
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
        self.setMinimumSize(860, 600)

        settings = load_settings(paths.settings_file())
        self.theme_name = str(settings.get("theme", "light"))

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        top = QtWidgets.QFrame()
        top.setObjectName("topBar")
        top.setFixedHeight(62)
        header = QtWidgets.QHBoxLayout(top)
        header.setContentsMargins(24, 0, 24, 0)
        header.setSpacing(12)

        outer = QtWidgets.QFrame()
        outer.setObjectName("monogramOuter")
        outer.setFixedSize(40, 40)
        ol = QtWidgets.QVBoxLayout(outer)
        ol.setContentsMargins(3, 3, 3, 3)
        self.monogram = QtWidgets.QLabel("V")
        self.monogram.setObjectName("monogram")
        self.monogram.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ol.addWidget(self.monogram)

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
        self.ws_label = ws_label = QtWidgets.QLabel("Workspace:")
        ws_label.setObjectName("wsLabel")
        header.addWidget(outer)
        header.addWidget(self.wordmark)
        header.addSpacing(2)
        self.brand_divider = _vline("brandDivider", 22)
        header.addWidget(self.brand_divider)
        header.addSpacing(2)
        header.addWidget(self.descriptor)
        header.addStretch(1)
        header.addWidget(self.sample_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addSpacing(4)
        header.addWidget(ws_label)
        header.addWidget(self.workspace_combo)
        header.addWidget(self.theme_btn)
        root.addWidget(top)
        root.addWidget(_hline("ruleBurgundy", 2))
        root.addWidget(_hline("ruleBrass", 1))

        # Context bar (centred items separated by thin rules)
        self.context_bar = QtWidgets.QFrame()
        self.context_bar.setObjectName("contextBar")
        self.context_bar.setFixedHeight(40)
        ctx = QtWidgets.QHBoxLayout(self.context_bar)
        ctx.setContentsMargins(8, 0, 8, 0)
        ctx.setSpacing(0)
        self.ctx_workspace = QtWidgets.QLabel()
        self.ctx_company = QtWidgets.QLabel("None selected")
        self.ctx_period = QtWidgets.QLabel("None selected")
        self.ctx_currency = QtWidgets.QLabel("None selected")
        self.ctx_status = QtWidgets.QLabel("—")
        items = [
            ("WORKSPACE", self.ctx_workspace, False),
            ("COMPANY", self.ctx_company, True),
            ("PERIOD", self.ctx_period, True),
            ("CURRENCY", self.ctx_currency, True),
            ("STATUS", self.ctx_status, True),
        ]
        self._ctx_cells: list[QtWidgets.QHBoxLayout] = []
        ctx.addStretch(1)
        for i, (key, value, none) in enumerate(items):
            if i:
                ctx.addWidget(_vline("ctxDivider", 18))
            cell = QtWidgets.QHBoxLayout()
            cell.setContentsMargins(24, 0, 24, 0)
            cell.setSpacing(7)
            k = QtWidgets.QLabel(key)
            k.setObjectName("ctxKey")
            value.setObjectName("ctxValueNone" if none else "ctxValue")
            cell.addWidget(k)
            cell.addWidget(value)
            ctx.addLayout(cell)
            self._ctx_cells.append(cell)
        ctx.addStretch(1)
        root.addWidget(self.context_bar)

        # Splitter: left | tabs | right
        self.splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setHandleWidth(1)

        left = QtWidgets.QFrame()
        left.setObjectName("leftPanel")
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(14, 16, 14, 14)
        ll.setSpacing(8)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search (Planned)")
        self.search.setClearButtonEnabled(True)
        self.search.setMaxLength(200)
        self.search.setToolTip("Global search is Planned for a later level.")
        ll.addWidget(self.search)
        ll.addSpacing(6)

        self.left_panel = QtWidgets.QListWidget()
        self.left_panel.setObjectName("navList")
        self.left_panel.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for name in ("Universe", "Watchlist"):
            item = QtWidgets.QListWidgetItem(f"{name} (Planned)")
            item.setToolTip(f"{name} is Planned for a later level.")
            item.setSizeHint(QSize(0, 40))
            self.left_panel.addItem(item)
        self.nav_delegate = PlannedNavDelegate(self.left_panel)
        self.left_panel.setItemDelegate(self.nav_delegate)
        self.left_panel.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.left_panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.left_panel.setFixedHeight(84)
        ll.addWidget(self.left_panel)
        note = QtWidgets.QLabel("Companies and watchlists arrive in later levels.")
        note.setObjectName("plannedNote")
        note.setWordWrap(True)
        ll.addWidget(note)
        ll.addStretch(1)
        left.setMinimumWidth(150)
        left.setMaximumWidth(280)
        self.left_container = left

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tab_bar = PrivateBankTabBar()
        self.tabs.setTabBar(self.tab_bar)
        self.tabs.setDocumentMode(True)
        self.overview = OverviewPage()
        self.tabs.addTab(self.overview, "Overview")
        for name, implemented in TABS[1:]:
            label = name if implemented else f"{name} (Planned)"
            self.tabs.addTab(PlannedPage(name), label)

        right = QtWidgets.QFrame()
        right.setObjectName("inspector")
        rl2 = QtWidgets.QVBoxLayout(right)
        rl2.setContentsMargins(18, 16, 18, 14)
        rl2.setSpacing(0)
        it = QtWidgets.QLabel("Inspector")
        it.setObjectName("panelTitle")
        rl2.addWidget(it)
        rl2.addSpacing(4)
        self.insp_workspace = QtWidgets.QLabel()
        self.insp_id = QtWidgets.QLabel()
        self.insp_id.setObjectName("kvMono")
        self.insp_id.setWordWrap(True)
        self.insp_schema = QtWidgets.QLabel()
        self.insp_integrity = QtWidgets.QLabel()
        self.insp_fk = QtWidgets.QLabel()
        irows: list[tuple[str, QtWidgets.QLabel, bool]] = [
            ("Workspace", self.insp_workspace, False),
            ("Id", self.insp_id, True),
            ("Schema", self.insp_schema, False),
            ("Integrity", self.insp_integrity, False),
            ("Foreign keys", self.insp_fk, False),
        ]
        for key, v, stack in irows:
            kl = QtWidgets.QLabel(key)
            kl.setObjectName("kvKey")
            if not v.objectName():
                v.setObjectName("kvValue")
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if stack:
                col = QtWidgets.QVBoxLayout()
                col.setContentsMargins(0, 8, 0, 8)
                col.setSpacing(3)
                col.addWidget(kl)
                col.addWidget(v)
                rl2.addLayout(col)
            else:
                row2 = QtWidgets.QHBoxLayout()
                row2.setContentsMargins(0, 8, 0, 8)
                kl.setObjectName("kvKey")
                row2.addWidget(kl)
                row2.addStretch(1)
                row2.addWidget(v)
                rl2.addLayout(row2)
            rl2.addWidget(_hline("rowRule", 1))
        inote = QtWidgets.QLabel("Source and formula details appear here in later levels.")
        inote.setObjectName("plannedNote")
        inote.setWordWrap(True)
        rl2.addSpacing(12)
        rl2.addWidget(inote)
        rl2.addStretch(1)
        right.setMinimumWidth(170)
        right.setMaximumWidth(360)
        self.right_panel = right

        self.splitter.addWidget(left)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([222, 882, 262])
        root.addWidget(self.splitter, 1)

        # Status
        status = QtWidgets.QFrame()
        status.setObjectName("statusBarFrame")
        status.setFixedHeight(34)
        sl = QtWidgets.QHBoxLayout(status)
        sl.setContentsMargins(22, 0, 22, 0)
        sl.setSpacing(14)
        self.status_offline = QtWidgets.QLabel("Offline")
        self.status_offline.setObjectName("statusStrong")
        self.status_backup = QtWidgets.QLabel("Backup: —")
        self.status_backup.setObjectName("statusText")
        self.status_schema = QtWidgets.QLabel("")
        self.status_schema.setObjectName("statusText")
        self.status_integrity = QtWidgets.QLabel("")
        self.status_integrity.setObjectName("statusOk")
        self.status_msg = QtWidgets.QLabel("")
        self.status_msg.setObjectName("muted")
        self.status_msg.hide()
        sl.addWidget(self.status_offline)
        sl.addWidget(_vline("statusDivider", 16))
        sl.addWidget(self.status_backup)
        sl.addStretch(1)
        sl.addWidget(self.status_msg)
        sl.addWidget(self.status_schema)
        sl.addWidget(_vline("statusDivider", 16))
        sl.addWidget(self.status_integrity)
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
        self._apply_responsive()

    def _apply_responsive(self) -> None:
        """Compact the chrome on narrow / tiled windows so nothing is clipped."""
        w = self.width()
        compact_header = w < 1180
        self.descriptor.setVisible(not compact_header)
        self.brand_divider.setVisible(not compact_header)
        self.ws_label.setVisible(w >= 1000)
        # Short label as in the Private Bank mockup; the tooltip keeps the full meaning.
        if self.theme_name == "light":
            self.theme_btn.setText("Dark theme")
            self.theme_btn.setToolTip("Switch to dark theme")
        else:
            self.theme_btn.setText("Light theme")
            self.theme_btn.setToolTip("Switch to light theme")
        margin = 24 if w >= 1100 else 10
        for cell in self._ctx_cells:
            cell.setContentsMargins(margin, 0, margin, 0)
        narrow = w < 1100
        left_w, right_w = (176, 214) if narrow else (222, 262)
        if getattr(self, "_last_narrow", None) != narrow:
            self._last_narrow = narrow
            sizes = self.splitter.sizes()
            if sizes[0] > 0:
                sizes[0] = left_w
            if sizes[2] > 0:
                sizes[2] = right_w
            sizes[1] = max(200, w - sizes[0] - sizes[2])
            self.splitter.setSizes(sizes)
        self._left_w, self._right_w = left_w, right_w

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_responsive()

    def apply_theme(self, name: str) -> None:
        if name not in {"light", "dark"}:
            name = "light"
        self.theme_name = name
        app = QtWidgets.QApplication.instance()
        if isinstance(app, QtWidgets.QApplication):
            if "Inter" in self.fonts.values():
                font = QtGui.QFont()
                font.setFamilies(UI_FAMILIES)
                font.setPointSize(10)
                app.setFont(font)
            app.setStyleSheet(stylesheet(name))
        self.tab_bar.set_theme(name)
        self.nav_delegate.theme_name = name
        self.left_panel.viewport().update()
        self.overview.set_theme(name)
        self._apply_responsive()
        save_settings(
            self.paths.settings_file(), {"theme": name, "last_workspace": self.workspace.kind}
        )

    def toggle_theme(self) -> None:
        self.apply_theme("dark" if self.theme_name == "light" else "light")

    def refresh(self) -> None:
        self.sample_badge.setVisible(self.workspace.sample_mode)
        self.ctx_workspace.setText(self.workspace.kind.capitalize())
        report = build_health(self.paths, self.workspace)
        self.overview.show_report(self.workspace, report)
        self.status_backup.setText(f"Backup: {report.last_backup or 'No backup yet'}")
        self.status_schema.setText(f"Schema {report.schema_version}")
        ok = report.integrity == "ok"
        self.status_integrity.setObjectName("statusOk" if ok else "statusBad")
        self.status_integrity.setText(f"{'✓' if ok else '✕'}  Integrity {report.integrity}")
        self.status_integrity.style().unpolish(self.status_integrity)
        self.status_integrity.style().polish(self.status_integrity)
        self.status_msg.setText(f"schema {report.schema_version} · integrity {report.integrity}")

        self.insp_workspace.setText(report.kind)
        wid = report.workspace_id
        self.insp_id.setText(wid[:19] + "\n" + wid[19:] if len(wid) > 19 else wid)
        self.insp_schema.setText(str(report.schema_version))
        self.insp_integrity.setText(report.integrity)
        self.insp_integrity.setObjectName("okValue" if ok else "badValue")
        self.insp_integrity.style().unpolish(self.insp_integrity)
        self.insp_integrity.style().polish(self.insp_integrity)
        self.insp_fk.setText(str(report.foreign_keys))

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
            sizes[0] = 0 if sizes[0] > 0 else getattr(self, "_left_w", 222)
        else:
            sizes[2] = 0 if sizes[2] > 0 else getattr(self, "_right_w", 262)
        sizes[1] = max(sizes[1], 400)
        self.splitter.setSizes(sizes)

    def _cycle_tab(self, delta: int) -> None:
        n = self.tabs.count()
        self.tabs.setCurrentIndex((self.tabs.currentIndex() + delta) % n)

    def health_report(self) -> HealthReport:
        return build_health(self.paths, self.workspace)
