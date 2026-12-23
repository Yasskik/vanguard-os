"""Main application shell: tabs, context bar, panels, theme, keyboard navigation.

Visual identity: Direction A "Private Bank" (chosen by the owner on 21 Dec 2026).
Level 02: Overview, Companies, and Data Desk are live; later tabs remain visibly PLANNED.
"""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import QSize, Qt

from vanguard.application import data_desk as data_desk_svc
from vanguard.application import evidence as evidence_svc
from vanguard.application.health import HealthReport, build_health
from vanguard.application.workspaces import Workspace, open_or_create_workspace
from vanguard.domain.engine.trace import FormulaTrace, metric_trace
from vanguard.domain.engine.trace_adapters import research_trace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.infrastructure.settings import load_settings, save_settings
from vanguard.presentation.academy import AcademyPage
from vanguard.presentation.banking import BankingPage
from vanguard.presentation.companies import CompaniesPage
from vanguard.presentation.credit import CreditPage
from vanguard.presentation.data_desk import DataDeskPage
from vanguard.presentation.financials import FinancialsPage
from vanguard.presentation.formula_inspector import inspect
from vanguard.presentation.market import ResearchPage, ScreenerPage
from vanguard.presentation.opportunity import OpportunityPage
from vanguard.presentation.overview import OverviewPage
from vanguard.presentation.portfolio import PortfolioPage
from vanguard.presentation.research import ThesisPage
from vanguard.presentation.settings_data import SettingsDataPage
from vanguard.presentation.theme import accent_for, stylesheet, tokens_for
from vanguard.presentation.valuation import ValuationPage

TABS: list[tuple[str, bool]] = [
    ("Overview", True),
    ("Companies", True),
    ("Data Desk", True),
    ("Financials", True),
    ("Banking", True),
    ("Valuation", True),
    ("Credit", True),
    ("Screener", True),
    ("Portfolio", True),
    ("Macro", True),
    ("Research", True),
    ("Academy", True),
    ("Settings & Data", True),
    ("Opportunities", True),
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

    Planned tabs keep their full accessible text ("Financials (Planned)") but are drawn as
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
        left, right = 0, self.width()
        for b in self.findChildren(QtWidgets.QToolButton):
            if b.isVisible() and b.objectName() in ("ScrollLeftButton", "ScrollRightButton"):
                right = min(right, b.x())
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
                continue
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

        self._watchlist_mode = False
        self._inspected_doc_id: str | None = None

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

        # Context bar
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
            ("ACTIVE ISSUER", self.ctx_company, True),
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

        # Splitter: left (Live Search / Universe / Watchlist) | tabs | right (Source Inspector)
        self.splitter = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setHandleWidth(1)

        left = QtWidgets.QFrame()
        left.setObjectName("leftPanel")
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(14, 16, 14, 14)
        ll.setSpacing(8)

        ltitle = QtWidgets.QLabel("Universe")
        ltitle.setObjectName("panelTitle")
        ll.addWidget(ltitle)

        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search name, Arabic alias, ticker…")
        self.search.setClearButtonEnabled(True)
        self.search.setMaxLength(200)
        self.search.textChanged.connect(self._refresh_universe)
        ll.addWidget(self.search)

        pill_row = QtWidgets.QHBoxLayout()
        pill_row.setSpacing(6)
        self.btn_all_universe = QtWidgets.QPushButton("All")
        self.btn_all_universe.setObjectName("pillActive")
        self.btn_all_universe.clicked.connect(lambda: self._set_watchlist_mode(False))
        self.btn_watchlist = QtWidgets.QPushButton("Watchlist")
        self.btn_watchlist.setObjectName("pillIdle")
        self.btn_watchlist.clicked.connect(lambda: self._set_watchlist_mode(True))
        pill_row.addWidget(self.btn_all_universe, 1)
        pill_row.addWidget(self.btn_watchlist, 1)
        ll.addLayout(pill_row)

        self.left_panel = QtWidgets.QListWidget()
        self.left_panel.setObjectName("universeList")
        self.left_panel.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.left_panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.left_panel.itemClicked.connect(self._on_universe_clicked)
        ll.addWidget(self.left_panel, 1)

        left.setMinimumWidth(185)
        left.setMaximumWidth(280)
        self.left_container = left

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tab_bar = PrivateBankTabBar()
        self.tabs.setTabBar(self.tab_bar)
        self.tabs.setDocumentMode(True)

        self.overview = OverviewPage()
        self.companies_page = CompaniesPage()
        self.data_desk_page = DataDeskPage()
        self.financials_page = FinancialsPage()
        self.banking_page = BankingPage()
        self.valuation_page = ValuationPage()
        self.credit_page = CreditPage()
        self.screener_page = ScreenerPage()
        self.portfolio_page = PortfolioPage()
        self.macro_page = ResearchPage(True)
        self.thesis_page = ThesisPage()
        self.academy_page = AcademyPage()
        self.opportunity_page = OpportunityPage()
        self.settings_data_page = SettingsDataPage()
        self.settings_data_page.theme_requested.connect(self.apply_theme)
        self.settings_data_page.backup_completed.connect(self._backup_completed)
        self.overview.command_center.route.connect(self._route_command)
        self.thesis_page.changed.connect(self.overview.command_center.refresh)

        self.tabs.addTab(self.overview, "Overview")
        self.tabs.addTab(self.companies_page, "Companies")
        self.tabs.addTab(self.data_desk_page, "Data Desk")
        self.tabs.addTab(self.financials_page, "Financials")
        for name, implemented in TABS[4:]:
            if name == "Banking":
                self.tabs.addTab(self.banking_page, "Banking")
            elif name == "Valuation":
                self.tabs.addTab(self.valuation_page, "Valuation")
            elif name == "Credit":
                self.tabs.addTab(self.credit_page, "Credit")
            elif name == "Screener":
                self.tabs.addTab(self.screener_page, "Screener")
            elif name == "Portfolio":
                self.tabs.addTab(self.portfolio_page, "Portfolio")
            elif name == "Macro":
                self.tabs.addTab(self.macro_page, "Macro")
            elif name == "Research":
                self.tabs.addTab(self.thesis_page, "Research")
            elif name == "Academy":
                self.tabs.addTab(self.academy_page, "Academy")
            elif name == "Opportunities":
                self.tabs.addTab(self.opportunity_page, "Opportunities")
            elif name == "Settings & Data":
                self.tabs.addTab(self.settings_data_page, "Settings & Data")
            else:
                label = name if implemented else f"{name} (Planned)"
                self.tabs.addTab(PlannedPage(name), label)

        self.companies_page.issuer_selected.connect(self._on_issuer_selected)
        self.companies_page.universe_changed.connect(self.refresh)
        self.data_desk_page.fact_selected.connect(self._on_fact_selected)
        self.data_desk_page.revision_context_changed.connect(self._on_revision_context)
        self.data_desk_page.data_changed.connect(self.refresh)
        self.financials_page.fact_selected.connect(self._on_fact_selected)
        self.financials_page.metric_selected.connect(self._on_metric_selected)
        self.screener_page.value_selected.connect(self._on_research_value)
        self.portfolio_page.value_selected.connect(self._on_research_value)
        self.opportunity_page.trace_selected.connect(self._on_opportunity_trace)
        self.screener_page.desk.value_selected.connect(self._on_research_value)
        self.macro_page.value_selected.connect(self._on_research_value)

        # Right panel: Live Source Inspector + Workspace Health (scrollable, never clips)
        right = QtWidgets.QFrame()
        right.setObjectName("inspector")
        right_outer = QtWidgets.QVBoxLayout(right)
        right_outer.setContentsMargins(0, 0, 0, 0)
        right_scroll = QtWidgets.QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_inner = QtWidgets.QWidget()
        right_inner.setObjectName("inspector")
        rl2 = QtWidgets.QVBoxLayout(right_inner)
        rl2.setContentsMargins(12, 12, 18, 12)
        rl2.setSpacing(3)
        right_scroll.setWidget(right_inner)
        right_outer.addWidget(right_scroll)

        ft = QtWidgets.QLabel("Formula Inspector")
        ft.setObjectName("panelTitle")
        rl2.addWidget(ft)
        rl2.addSpacing(2)
        self.frm_metric = QtWidgets.QLabel("Select a ratio in Financials")
        self.frm_metric.setObjectName("kvValue")
        self.frm_metric.setWordWrap(True)
        self.frm_expr = QtWidgets.QLabel("—")
        self.frm_expr.setObjectName("kvMono")
        self.frm_expr.setWordWrap(True)
        self.frm_status = QtWidgets.QLabel("—")
        self.frm_status.setWordWrap(True)
        self.frm_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.frm_operands = QtWidgets.QLabel("—")
        self.frm_operands.setObjectName("kvMono")
        self.frm_operands.setWordWrap(True)
        for key, v, stack in (
            ("Metric", self.frm_metric, True),
            ("Formula", self.frm_expr, True),
            ("Status", self.frm_status, True),
            ("Operands", self.frm_operands, True),
        ):
            self._add_kv(rl2, key, v, stack)
        self.learn_inspected_btn = QtWidgets.QPushButton("Learn Metric")
        self.learn_inspected_btn.setObjectName("subtleBtn")
        self.learn_inspected_btn.setEnabled(False)
        self.learn_inspected_btn.clicked.connect(self._open_inspected_lesson)
        rl2.addSpacing(4)
        rl2.addWidget(self.learn_inspected_btn)
        self._active_formula_trace: FormulaTrace | None = None
        self.detail_formula_btn = QtWidgets.QPushButton("ⓘ Full Formula Inspector")
        self.detail_formula_btn.setEnabled(False)
        self.detail_formula_btn.clicked.connect(self._open_full_formula)
        rl2.addWidget(self.detail_formula_btn)
        rl2.addSpacing(10)
        self._inspected_metric_id: str | None = None

        it = QtWidgets.QLabel("Source Inspector")
        it.setObjectName("panelTitle")
        rl2.addWidget(it)
        rl2.addSpacing(4)

        self.src_account = QtWidgets.QLabel("No fact selected")
        self.src_account.setObjectName("kvValue")
        self.src_account.setWordWrap(True)
        self.src_value = QtWidgets.QLabel("—")
        self.src_value.setWordWrap(True)
        self.src_period = QtWidgets.QLabel("—")
        self.src_period.setWordWrap(True)
        self.src_file = QtWidgets.QLabel("—")
        self.src_file.setWordWrap(True)
        self.src_locator = QtWidgets.QLabel("—")
        self.src_locator.setWordWrap(True)
        self.src_sha = QtWidgets.QLabel("—")
        self.src_sha.setObjectName("kvMono")
        self.src_sha.setWordWrap(True)
        self.src_verified = QtWidgets.QLabel("—")
        self.src_verified.setWordWrap(True)

        srows: list[tuple[str, QtWidgets.QLabel, bool]] = [
            ("Account", self.src_account, True),
            ("Value", self.src_value, True),
            ("Period", self.src_period, True),
            ("Source File", self.src_file, True),
            ("Locator", self.src_locator, True),
            ("SHA-256", self.src_sha, True),
            ("Vault", self.src_verified, True),
        ]
        for key, v, stack in srows:
            self._add_kv(rl2, key, v, stack)

        self.open_source_btn = QtWidgets.QPushButton("Open Source File")
        self.open_source_btn.setObjectName("subtleBtn")
        self.open_source_btn.setEnabled(False)
        self.open_source_btn.clicked.connect(self._open_inspected_source)
        rl2.addSpacing(6)
        rl2.addWidget(self.open_source_btn)
        rl2.addSpacing(12)

        wt = QtWidgets.QLabel("Workspace Health")
        wt.setObjectName("panelTitle")
        rl2.addWidget(wt)
        rl2.addSpacing(2)
        self.insp_workspace = QtWidgets.QLabel()
        self.insp_id = QtWidgets.QLabel()
        self.insp_id.setObjectName("kvMono")
        self.insp_id.setWordWrap(True)
        self.insp_schema = QtWidgets.QLabel()
        self.insp_integrity = QtWidgets.QLabel()
        self.insp_fk = QtWidgets.QLabel()
        for key, v, stack in (
            ("Workspace", self.insp_workspace, False),
            ("Id", self.insp_id, True),
            ("Schema", self.insp_schema, False),
            ("Integrity", self.insp_integrity, False),
            ("Foreign keys", self.insp_fk, False),
        ):
            self._add_kv(rl2, key, v, stack)

        rl2.addStretch(1)
        right.setMinimumWidth(220)
        right.setMaximumWidth(360)
        self.right_panel = right
        self.tabs.currentChanged.connect(self._research_tab_changed)
        self.tabs.currentChanged.connect(self._integrated_tab_changed)

        self.splitter.addWidget(left)
        self.splitter.addWidget(self.tabs)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([210, 886, 270])
        root.addWidget(self.splitter, 1)

        # Status bar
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
        self._command_palette = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Shift+K"), self)
        self._command_palette.activated.connect(self._open_command_palette)

        self.apply_theme(self.theme_name)
        self.refresh()
        self._apply_responsive()

    @staticmethod
    def _add_kv(
        parent_layout: QtWidgets.QVBoxLayout,
        key: str,
        v: QtWidgets.QLabel,
        stack: bool,
    ) -> None:
        kl = QtWidgets.QLabel(key)
        kl.setObjectName("kvKey")
        if not v.objectName():
            v.setObjectName("kvValue")
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if stack:
            col = QtWidgets.QVBoxLayout()
            col.setContentsMargins(0, 5, 0, 5)
            col.setSpacing(2)
            col.addWidget(kl)
            col.addWidget(v)
            parent_layout.addLayout(col)
        else:
            row2 = QtWidgets.QHBoxLayout()
            row2.setContentsMargins(0, 5, 0, 5)
            row2.addWidget(kl)
            row2.addStretch(1)
            row2.addWidget(v)
            parent_layout.addLayout(row2)
        parent_layout.addWidget(_hline("rowRule", 1))

    def _set_watchlist_mode(self, watched_only: bool) -> None:
        self._watchlist_mode = watched_only
        self.btn_all_universe.setObjectName("pillIdle" if watched_only else "pillActive")
        self.btn_watchlist.setObjectName("pillActive" if watched_only else "pillIdle")
        for b in (self.btn_all_universe, self.btn_watchlist):
            style = b.style()
            if style is not None:
                style.unpolish(b)
                style.polish(b)
        self._refresh_universe()

    def _refresh_universe(self) -> None:
        q = self.search.text().strip()
        conn = connect(self.workspace.db_path, create=False)
        try:
            issuers = (
                companies_repo.search_issuers(conn, q, include_archived=False)
                if q
                else companies_repo.list_issuers(
                    conn, include_archived=False, watchlist_only=self._watchlist_mode
                )
            )
            wl_ids = companies_repo.list_watchlist_issuer_ids(conn)
            if q and self._watchlist_mode:
                issuers = [i for i in issuers if i.id in wl_ids]
            tickers = {i.id: companies_repo.active_ticker_for_issuer(conn, i.id) for i in issuers}
        finally:
            conn.close()

        self.left_panel.clear()
        for iss in issuers:
            star = "★ " if iss.id in wl_ids else ""
            tk = tickers.get(iss.id, "—")
            short_tk = tk.split(":")[-1] if ":" in tk else tk
            label = f"{star}{iss.code or iss.id} · {short_tk}"
            item = QtWidgets.QListWidgetItem(label)
            item.setToolTip(f"{iss.legal_name_en}\n{iss.legal_name_ar}")
            item.setData(Qt.ItemDataRole.UserRole, iss.id)
            item.setSizeHint(QSize(0, 34))
            self.left_panel.addItem(item)

    def _on_universe_clicked(self, item: QtWidgets.QListWidgetItem) -> None:
        issuer_id = item.data(Qt.ItemDataRole.UserRole)
        if issuer_id:
            self._on_issuer_selected(str(issuer_id))

    def _on_issuer_selected(self, issuer_id: str) -> None:
        self._active_formula_trace = None
        self.detail_formula_btn.setEnabled(False)
        conn = connect(self.workspace.db_path, create=False)
        try:
            iss = companies_repo.get_issuer(conn, issuer_id)
            tk = companies_repo.active_ticker_for_issuer(conn, issuer_id)
        finally:
            conn.close()
        self.ctx_company.setText(f"{iss.code or iss.id} ({tk})")
        self.ctx_company.setObjectName("ctxValue")
        self.ctx_currency.setText(self._facts_currency(issuer_id, iss.reporting_currency))
        self.ctx_currency.setObjectName("ctxValue")
        for lbl in (self.ctx_company, self.ctx_currency):
            style = lbl.style()
            if style is not None:
                style.unpolish(lbl)
                style.polish(lbl)
        self.companies_page.select_issuer(issuer_id)
        self.data_desk_page.select_issuer(issuer_id)
        self.financials_page.select_issuer(issuer_id)
        self.banking_page.select_issuer(issuer_id)
        self.valuation_page.select_issuer(issuer_id)
        self.credit_page.select_issuer(issuer_id)
        self.opportunity_page.issuer_id = issuer_id

    def _facts_currency(self, issuer_id: str, reporting_currency: str) -> str:
        """Currency as printed on the issuer's stored facts (no conversion).

        The issuer record's reporting_currency can differ from the currency printed on
        its facts (e.g. DEMO-BANK is recorded as USD but its facts are in XTS). The bar
        shows the facts' own currency, or lists them when facts use several currencies.
        """
        conn = connect(self.workspace.db_path, create=False)
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT f.currency
                FROM fact f
                JOIN statement_revision r ON r.id = f.revision_id
                JOIN period p ON p.id = r.period_id
                WHERE p.issuer_id = ? AND f.currency IS NOT NULL AND f.currency != ''
                ORDER BY f.currency
                """,
                (issuer_id,),
            ).fetchall()
        finally:
            conn.close()
        currencies = [str(r[0]) for r in rows]
        text = " / ".join(currencies) if currencies else reporting_currency
        if currencies and reporting_currency and reporting_currency not in currencies:
            self.ctx_currency.setToolTip(
                f"Currency as printed on the stored facts: {text}. "
                f"Issuer record says {reporting_currency}. No conversion is applied."
            )
        else:
            self.ctx_currency.setToolTip("Currency as printed on the stored facts. No conversion.")
        return text

    def _on_revision_context(self, period_label: str, currency: str, status: str) -> None:
        self.ctx_period.setText(period_label)
        self.ctx_period.setObjectName("ctxValue")
        self.ctx_currency.setText(currency)
        self.ctx_currency.setObjectName("ctxValue")
        self.ctx_status.setText(status)
        self.ctx_status.setObjectName("ctxValue")
        for lbl in (self.ctx_period, self.ctx_currency, self.ctx_status):
            style = lbl.style()
            if style is not None:
                style.unpolish(lbl)
                style.polish(lbl)

    def _on_fact_selected(self, fact_id: str) -> None:
        conn = connect(self.workspace.db_path, create=False)
        try:
            insp = data_desk_svc.inspect_fact_source(conn, self.workspace.path, fact_id)
        finally:
            conn.close()

        f = insp.fact
        self.src_account.setText(f"{f.account_id or '(Unmapped)'} — {f.raw_label}")
        self.src_value.setText(f"{f.display_value} · {f.value_state.value}")
        self.src_period.setText(f"{insp.period.period_end} · R{insp.revision.revision_no}")
        if insp.source:
            self._inspected_doc_id = insp.source.id
            fname = insp.source.original_name
            self.src_file.setText(fname if len(fname) <= 24 else fname[:21] + "…")
            self.src_file.setToolTip(fname)
            sha = insp.source.sha256
            self.src_sha.setText(sha[:18] + "…")
            self.src_sha.setToolTip(sha)
            self.src_verified.setText("✓ Verified" if insp.hash_verified else "✕ Missing/Mismatch")
            self.src_verified.setObjectName("okValue" if insp.hash_verified else "badValue")
            self.open_source_btn.setEnabled(insp.hash_verified)
        else:
            self._inspected_doc_id = None
            self.src_file.setText("Unlinked / Manual")
            self.src_sha.setText("—")
            self.src_verified.setText("No vault file")
            self.src_verified.setObjectName("kvValue")
            self.open_source_btn.setEnabled(False)
        self.src_locator.setText(f.source_locator or "—")
        style = self.src_verified.style()
        if style is not None:
            style.unpolish(self.src_verified)
            style.polish(self.src_verified)

    def _on_metric_selected(self, metric: object, _sources: object) -> None:
        from vanguard.domain.engine.registry import FORMULA_REGISTRY
        from vanguard.domain.engine.results import MetricResult

        if not isinstance(metric, MetricResult):
            return
        self._active_formula_trace = metric_trace(metric)
        self.detail_formula_btn.setEnabled(True)
        self._inspected_metric_id = metric.metric_id
        entry = FORMULA_REGISTRY.get(metric.metric_id)
        name = entry.name_en if entry else metric.metric_id
        val_txt = metric.format_display()
        self.frm_metric.setText(f"{name} ({metric.period_end}): {val_txt}")
        self.frm_expr.setText(
            f"{metric.formula_text}  [v{metric.formula_version}]\n{metric.substituted_expression()}"
        )
        warn_s = f" · {metric.warnings[0]}" if metric.warnings else ""
        self.frm_status.setText(f"{metric.status.value}{warn_s}")
        op_lines = [
            f"{o.name} = {format(o.value, ',') if o.value is not None else o.value_state.value} ({o.period_end})"
            for o in metric.operands
        ]
        self.frm_operands.setText("\n".join(op_lines) if op_lines else "—")
        self.learn_inspected_btn.setEnabled(True)

    def _research_tab_changed(self, index: int) -> None:
        self._active_formula_trace = None
        self.detail_formula_btn.setEnabled(False)
        if self.tabs.tabText(index) not in (
            "Overview",
            "Screener",
            "Macro",
            "Portfolio",
            "Research",
            "Academy",
        ):
            return
        if self.tabs.tabText(index) == "Portfolio":
            self.portfolio_page.refresh()
        self._inspected_metric_id = None
        self._inspected_doc_id = None
        self.frm_metric.setText("Select a research value")
        self.frm_expr.setText("—")
        self.frm_status.setText("—")
        self.frm_operands.setText("—")
        self.frm_operands.setToolTip("")
        self.learn_inspected_btn.setEnabled(False)
        self.open_source_btn.setEnabled(False)
        self.src_account.setText("Select an observation")
        for label in (
            self.src_value,
            self.src_period,
            self.src_file,
            self.src_locator,
            self.src_sha,
            self.src_verified,
        ):
            label.setText("—")
            label.setToolTip("")

    def _on_research_value(self, value: object) -> None:
        from vanguard.domain.engine.market import ResearchValue
        from vanguard.domain.engine.registry import FORMULA_REGISTRY

        if not isinstance(value, ResearchValue):
            return
        self._active_formula_trace = research_trace(value)
        self.detail_formula_btn.setEnabled(True)
        self._inspected_metric_id = value.metric
        self.frm_status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.src_locator.setTextFormat(Qt.TextFormat.PlainText)
        self.frm_metric.setText(f"{value.metric}: {value.value} {value.unit}")
        self.frm_expr.setText(f"{value.formula} [v{value.version}]")
        self.frm_status.setText(f"{value.status.value} · {value.reason}")
        self.frm_operands.setText(
            "\n".join(x[:12] + "…" if len(x) > 12 else x for x in value.inputs) or "—"
        )
        self.frm_operands.setToolTip("\n".join(value.inputs))
        self._inspected_doc_id = None
        self.open_source_btn.setEnabled(False)
        self.src_account.setText("Research observation / fact lineage")
        self.src_file.setText("Manual / imported research records")
        self.src_sha.setText("—")
        self.src_verified.setText("See individual sources")
        self.src_value.setText("—")
        self.src_period.setText("—")
        self.src_locator.setText("Select an observation for full provenance")
        self.src_locator.setToolTip("")
        conn = connect(self.workspace.db_path, create=False)
        try:
            records = [
                conn.execute("SELECT * FROM research_observation WHERE id=?", (i,)).fetchone()
                for i in value.inputs
            ]
            observed = [r for r in records if r is not None]
            if observed:
                self.src_value.setText(
                    "\n".join(f"{r['value_text']} × {r['scale']}" for r in observed)
                )
                self.src_period.setText(
                    "\n".join(f"{r['observed']} (released {r['released']})" for r in observed)
                )
                sources = "\n".join(r["source"] for r in observed)
                self.src_locator.setText(sources)
                self.src_locator.setToolTip(sources)
        finally:
            conn.close()
        self.learn_inspected_btn.setEnabled(value.metric in FORMULA_REGISTRY)

    def _on_opportunity_trace(self, trace: object) -> None:
        if self.tabs.currentWidget() is not self.opportunity_page:
            return
        self._active_formula_trace = trace if isinstance(trace, FormulaTrace) else None
        self.detail_formula_btn.setEnabled(self._active_formula_trace is not None)
        self.learn_inspected_btn.setEnabled(False)
        self._inspected_metric_id = None
        self._inspected_doc_id = None
        self.open_source_btn.setEnabled(False)
        self.frm_metric.setText(
            f"{trace.metric}: {trace.result.value} {trace.result.unit}"
            if isinstance(trace, FormulaTrace)
            else "Select an opportunity result"
        )
        self.frm_expr.setText(trace.substitution if isinstance(trace, FormulaTrace) else "—")
        self.frm_status.setText(trace.status.value if isinstance(trace, FormulaTrace) else "—")
        self.frm_operands.setText(
            "See full calculation" if isinstance(trace, FormulaTrace) else "—"
        )
        self.frm_operands.setToolTip("")
        self.src_account.setText("Opportunity assumptions / linked evidence")
        self.src_value.setText("—")
        self.src_period.setText(trace.as_of if isinstance(trace, FormulaTrace) else "—")
        self.src_file.setText("Frozen/local evidence")
        self.src_sha.setText("—")
        self.src_verified.setText("See exact captured inputs")
        self.src_locator.setText("Open the full inspector or Evidence tab")
        self.src_locator.setToolTip("")

    def _open_full_formula(self) -> None:
        if self._active_formula_trace is not None:
            inspect(
                self,
                self._active_formula_trace,
                db_path=self.workspace.db_path,
                learn=self.financials_page.open_lesson,
            )

    def _open_inspected_lesson(self) -> None:
        if self._inspected_metric_id:
            self.financials_page.open_lesson(self._inspected_metric_id)

    def _open_inspected_source(self) -> None:
        if not self._inspected_doc_id:
            return
        conn = connect(self.workspace.db_path, create=False)
        try:
            evidence_svc.open_document(conn, self.workspace.path, self._inspected_doc_id)
        finally:
            conn.close()

    def _apply_responsive(self) -> None:
        w = self.width()
        compact_header = w < 1180
        self.descriptor.setVisible(not compact_header)
        self.brand_divider.setVisible(not compact_header)
        self.ws_label.setVisible(w >= 1000)
        if self.theme_name == "light":
            self.theme_btn.setText("Dark theme")
            self.theme_btn.setToolTip("Switch to dark theme")
        else:
            self.theme_btn.setText("Light theme")
            self.theme_btn.setToolTip("Switch to light theme")
        margin = 20 if w >= 1100 else 8
        for cell in self._ctx_cells:
            cell.setContentsMargins(margin, 0, margin, 0)
        narrow = w < 1100
        left_w, right_w = (186, 224) if narrow else (210, 270)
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
        self.overview.set_theme(name)
        self.financials_page.set_theme(name)
        self.banking_page.set_theme(name)
        self.credit_page.set_theme(name)
        self.valuation_page.set_theme(name)
        self.screener_page.set_theme(name)
        self.portfolio_page.set_theme(name)
        self.opportunity_page.set_theme(name)
        self.settings_data_page.theme.blockSignals(True)
        self.settings_data_page.theme.setCurrentText(name)
        self.settings_data_page.theme.blockSignals(False)
        self.macro_page.set_theme(name)
        self._apply_responsive()
        save_settings(
            self.paths.settings_file(), {"theme": name, "last_workspace": self.workspace.kind}
        )

    def _backup_completed(self, stamp: str) -> None:
        self.status_backup.setText(f"Backup: {stamp}")

    def toggle_theme(self) -> None:
        self.apply_theme("dark" if self.theme_name == "light" else "light")

    def refresh(self) -> None:
        self.sample_badge.setVisible(self.workspace.sample_mode)
        self.ctx_workspace.setText(self.workspace.kind.capitalize())
        report = build_health(self.paths, self.workspace)
        self.overview.show_report(self.workspace, report)
        self.companies_page.set_database(self.workspace.db_path)
        self.data_desk_page.set_workspace(
            self.workspace.db_path,
            self.workspace.path,
            self.paths.workspace_documents(self.workspace.kind),
        )
        self.financials_page.set_workspace(self.workspace.db_path, self.workspace.path)
        self.banking_page.set_workspace(
            self.workspace.db_path, self.workspace.path, sample_mode=self.workspace.sample_mode
        )
        self.valuation_page.set_workspace(self.workspace.db_path, self.workspace.path)
        self.credit_page.set_workspace(
            self.workspace.db_path, self.workspace.path, sample_mode=self.workspace.sample_mode
        )
        self.screener_page.set_workspace(self.workspace.db_path, self.workspace.sample_mode)
        self.portfolio_page.set_workspace(self.workspace.db_path, self.workspace.sample_mode)
        self.macro_page.set_workspace(self.workspace.db_path, self.workspace.sample_mode)
        self.thesis_page.set_workspace(
            self.workspace.db_path, self.workspace.path, self.workspace.sample_mode
        )
        self.academy_page.set_workspace(self.workspace.db_path)
        self.opportunity_page.set_workspace(self.workspace.db_path, self.workspace.sample_mode)
        self.settings_data_page.set_workspace(self.paths, self.workspace)
        self._refresh_universe()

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
        self.insp_id.setText(wid[:18] + "…" if len(wid) > 18 else wid)
        self.insp_id.setToolTip(wid)
        self.insp_schema.setText(str(report.schema_version))
        self.insp_integrity.setText(report.integrity)
        self.insp_integrity.setObjectName("okValue" if ok else "badValue")
        self.insp_integrity.style().unpolish(self.insp_integrity)
        self.insp_integrity.style().polish(self.insp_integrity)
        self.insp_fk.setText(str(report.foreign_keys))
        self._research_tab_changed(self.tabs.currentIndex())

    def _open_command_palette(self) -> None:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Go to module or issuer")
        dlg.resize(480, 400)
        layout = QtWidgets.QVBoxLayout(dlg)
        search = QtWidgets.QLineEdit()
        search.setPlaceholderText("Search modules and local issuers…")
        layout.addWidget(search)
        items = QtWidgets.QListWidget()
        layout.addWidget(items)
        choices = [(name, name, "") for name, enabled in TABS if enabled]
        conn = connect(self.workspace.db_path, create=False)
        try:
            choices.extend(
                (f"{i.code or i.id} · {i.legal_name_en}", "Companies", i.id)
                for i in companies_repo.list_issuers(conn, include_archived=False)
            )
        finally:
            conn.close()

        def refill(query: str) -> None:
            items.clear()
            for title, route, rid in choices:
                if query.casefold() in title.casefold():
                    item = QtWidgets.QListWidgetItem(title)
                    item.setData(Qt.ItemDataRole.UserRole, (route, rid))
                    items.addItem(item)
            if items.count():
                items.setCurrentRow(0)

        def activate() -> None:
            item = items.currentItem()
            if item is not None:
                name, rid = item.data(Qt.ItemDataRole.UserRole)
                dlg.accept()
                self._route_command(str(name), str(rid))

        search.textChanged.connect(refill)
        search.returnPressed.connect(activate)
        items.itemDoubleClicked.connect(lambda _item: activate())
        refill("")
        search.setFocus()
        dlg.exec()

    def _integrated_tab_changed(self, index: int) -> None:
        name = self.tabs.tabText(index)
        if name == "Overview":
            self.overview.command_center.set_workspace(
                self.workspace.db_path, self.workspace.sample_mode
            )
        elif name == "Research":
            self.thesis_page.load_evidence()
            self.thesis_page.refresh_history()
        elif name == "Academy":
            self.academy_page.refresh()
        elif name == "Settings & Data":
            self.settings_data_page.refresh()
        elif name == "Opportunities":
            self.opportunity_page.refresh_history()
            self._on_opportunity_trace(None)

    def _route_command(self, name: str, record_id: str) -> None:
        if record_id and name in ("Companies", "Financials", "Data Desk"):
            self._on_issuer_selected(record_id)
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == name:
                self.tabs.setCurrentIndex(i)
                break
        if name == "Portfolio":
            cc = self.overview.command_center
            index = self.portfolio_page.select.findData(record_id)
            if index >= 0:
                self.portfolio_page.select.setCurrentIndex(index)
            self.portfolio_page.start.setText(cc.start.text())
            self.portfolio_page.end.setText(cc.end.text())
            self.portfolio_page.refresh()
        elif name == "Research" and record_id:
            self.thesis_page.load_version(record_id)

    def _workspace_changed(self, _index: int) -> None:
        kind = str(self.workspace_combo.currentData())
        if kind == self.workspace.kind:
            return
        self._active_formula_trace = None
        self.detail_formula_btn.setEnabled(False)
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
