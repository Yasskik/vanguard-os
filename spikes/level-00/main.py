"""VANGUARD OS Level 00 disposable UI spike (PySide6 Qt Widgets).

Never imported by src/. Synthetic data only. No network access.
Usage:
  python main.py                          # interactive
  python main.py --screenshots DIR        # render evidence screenshots and exit
  python main.py --smoke                  # open, show, exit 0 (offline launch check)
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import typing
from pathlib import Path

T0 = time.perf_counter()

from PySide6 import QtCharts, QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spike_data  # noqa: E402
import spike_storage as st  # noqa: E402

LIGHT = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#B7657D",
    "bg": "#F7F7FA",
    "surface": "#FFFFFF",
    "text": "#15202B",
    "border": "#C8CED7",
    "positive": "#177653",
    "adverse": "#B94B50",
    "warning": "#B77A1B",
    "muted": "#64748B",
    "selection": "#F1DDE3",
}
DARK = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#B7657D",
    "bg": "#10141C",
    "surface": "#1B2330",
    "text": "#E9EDF5",
    "border": "#526075",
    "positive": "#3FA37C",
    "adverse": "#E07A7F",
    "warning": "#D9A24A",
    "muted": "#94A3B8",
    "selection": "#3A2230",
}

TABS = [
    ("Overview", True),
    ("Companies", True),
    ("Data Desk", True),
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
    loaded = {}
    for f in sorted((HERE / "assets" / "fonts").glob("*.ttf")):
        fid = QtGui.QFontDatabase.addApplicationFont(str(f))
        fams = QtGui.QFontDatabase.applicationFontFamilies(fid) if fid != -1 else []
        loaded[f.name] = fams[0] if fams else "FAILED"
    return loaded


def stylesheet(t: dict[str, str]) -> str:
    return f"""
    QMainWindow, QWidget {{ background: {t["bg"]}; color: {t["text"]}; }}
    QLabel#wordmark {{ color: {t["brand"]}; font-weight: 700; font-size: 16px; letter-spacing: 1px; }}
    QLabel#descriptor {{ color: {t["muted"]}; }}
    QLabel#demoBadge {{ background: {t["warning"]}; color: #FFFFFF; padding: 2px 8px; border-radius: 3px; font-weight: 600; }}
    QLabel#arabic {{ font-family: 'IBM Plex Sans Arabic'; font-size: 15px; color: {t["text"]}; }}
    QFrame#contextBar {{ background: {t["surface"]}; border: 1px solid {t["border"]}; }}
    QTabWidget::pane {{ border: 1px solid {t["border"]}; background: {t["surface"]}; }}
    QTabBar::tab {{ background: {t["bg"]}; color: {t["text"]}; padding: 6px 12px; border: 1px solid {t["border"]}; border-bottom: none; }}
    QTabBar::tab:selected {{ background: {t["brand"]}; color: #FFFFFF; }}
    QTabBar::tab:disabled {{ color: {t["muted"]}; }}
    QTabBar::tab:focus {{ border: 2px solid {t["rose"]}; }}
    QTableView {{ background: {t["surface"]}; color: {t["text"]}; gridline-color: {t["border"]};
                 selection-background-color: {t["selection"]}; selection-color: {t["text"]}; }}
    QHeaderView::section {{ background: {t["bg"]}; color: {t["text"]}; border: 1px solid {t["border"]}; padding: 4px; font-weight: 600; }}
    QGroupBox {{ border: 1px solid {t["border"]}; margin-top: 8px; background: {t["surface"]}; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 8px; color: {t["brand"]}; font-weight: 600; }}
    QPushButton {{ background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["border"]}; padding: 4px 10px; }}
    QPushButton:focus {{ border: 2px solid {t["rose"]}; }}
    QStatusBar {{ background: {t["surface"]}; color: {t["muted"]}; border-top: 1px solid {t["border"]}; }}
    QTextEdit {{ background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["border"]}; }}
    """


class FactsModel(QtCore.QAbstractTableModel):
    HEADERS: typing.ClassVar[list[str]] = [
        "Account",
        "Period end",
        "Value",
        "Unit",
        "Scale",
        "State",
        "Source",
        "Locator",
    ]

    def __init__(self, rows: list[spike_data.FactRow]) -> None:
        super().__init__()
        self.rows = rows

    def rowCount(self, parent=QtCore.QModelIndex()) -> int:  # noqa: B008
        return len(self.rows)

    def columnCount(self, parent=QtCore.QModelIndex()) -> int:  # noqa: B008
        return len(self.HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.HEADERS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            vals = [
                r.account,
                r.period_end,
                r.display_value,
                r.unit,
                str(r.scale),
                r.state,
                r.source_file,
                r.source_locator,
            ]
            return vals[index.column()]
        if role == Qt.ItemDataRole.TextAlignmentRole and index.column() in (2, 4):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.FontRole and r.state == "Missing" and index.column() == 2:
            f = QtGui.QFont()
            f.setItalic(True)
            return f
        return None


class SpikeWindow(QtWidgets.QMainWindow):
    def __init__(self, db: Path) -> None:
        super().__init__()
        self.db = db
        self.facts = spike_data.load_facts(db)
        self.theme_name = "light"
        self.setWindowTitle("VANGUARD OS - Level 00 spike (synthetic demo)")
        self.resize(1366, 768)
        self.fonts = load_fonts()
        app_inst = QtWidgets.QApplication.instance()
        if isinstance(app_inst, QtWidgets.QApplication):
            app_inst.setFont(QtGui.QFont("Inter", 10))
        self._build()
        self.apply_theme("light")

    # ---------- UI construction ----------
    def _build(self) -> None:
        central = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 4)

        header = QtWidgets.QHBoxLayout()
        wm = QtWidgets.QLabel("VANGUARD OS")
        wm.setObjectName("wordmark")
        desc = QtWidgets.QLabel("Financial Research Workstation - Level 00 spike")
        desc.setObjectName("descriptor")
        badge = QtWidgets.QLabel("DEMO - synthetic data")
        badge.setObjectName("demoBadge")
        self.arabic = QtWidgets.QLabel("القوائم المالية  |  مكتب البيانات")
        self.arabic.setObjectName("arabic")
        self.arabic.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.arabic.setToolTip("Arabic sample label rendered with bundled IBM Plex Sans Arabic")
        self.theme_btn = QtWidgets.QPushButton("Switch to dark theme")
        self.theme_btn.setCheckable(True)
        self.theme_btn.clicked.connect(self.toggle_theme)
        for w in (wm, desc, badge):
            header.addWidget(w)
        header.addStretch(1)
        header.addWidget(self.arabic)
        header.addSpacing(12)
        header.addWidget(self.theme_btn)
        root.addLayout(header)

        ctx = QtWidgets.QFrame()
        ctx.setObjectName("contextBar")
        cl = QtWidgets.QHBoxLayout(ctx)
        cl.setContentsMargins(8, 4, 8, 4)
        for txt in (
            "Workspace: DEMO (synthetic)",
            "Company: DEMO-CORP Cedar Sample Manufacturing",
            "Period: FY2025 annual",
            "Currency: XTS (test currency)",
            "State: Entered",
        ):
            cl.addWidget(QtWidgets.QLabel(txt))
            cl.addSpacing(16)
        cl.addStretch(1)
        root.addWidget(ctx)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setDocumentMode(True)
        for name, implemented in TABS:
            if name == "Data Desk":
                page = self._datadesk_page()
            elif name == "Overview":
                page = self._overview_page()
            elif name == "Companies":
                page = self._companies_page()
            else:
                page = self._planned_page(name)
            label = name if implemented else f"{name} (Planned)"
            idx = self.tabs.addTab(page, label)
            if not implemented:
                self.tabs.setTabEnabled(idx, False)
                self.tabs.setTabToolTip(idx, "Planned - not implemented in this spike")
        root.addWidget(self.tabs, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Offline spike - no network used")

    def _overview_page(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        n = len(self.facts)
        missing = sum(1 for f in self.facts if f.state == "Missing")
        lay.addWidget(
            QtWidgets.QLabel(
                f"Spike workspace health: {n} fact rows loaded from synthetic fixtures "
                f"({missing} Missing, shown as 'Missing', never 0)."
            )
        )
        lay.addWidget(
            QtWidgets.QLabel(
                "Overview dashboard is Planned for later levels. No research metrics are shown."
            )
        )
        lay.addStretch(1)
        return w

    def _companies_page(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.addWidget(QtWidgets.QLabel("DEMO-CORP - Cedar Sample Manufacturing (synthetic issuer)"))
        lay.addWidget(QtWidgets.QLabel("Company registry features are Planned for Level 02."))
        lay.addStretch(1)
        return w

    def _planned_page(self, name: str) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.addWidget(QtWidgets.QLabel(f"{name}: Planned - not implemented."))
        lay.addStretch(1)
        return w

    def _datadesk_page(self) -> QtWidgets.QWidget:
        split = QtWidgets.QSplitter(Qt.Orientation.Horizontal)

        grid_box = QtWidgets.QGroupBox("Data grid - synthetic facts (DEMO-CORP)")
        gl = QtWidgets.QVBoxLayout(grid_box)
        self.model = FactsModel(self.facts)
        self.grid = QtWidgets.QTableView()
        self.grid.setModel(self.model)
        self.grid.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.grid.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid.verticalHeader().setVisible(False)
        self.grid.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.ResizeToContents
        )
        self.grid.horizontalHeader().setStretchLastSection(True)
        self.grid.selectionModel().currentRowChanged.connect(self._grid_row_changed)
        gl.addWidget(self.grid)
        split.addWidget(grid_box)

        right = QtWidgets.QSplitter(Qt.Orientation.Vertical)
        chart_box = QtWidgets.QGroupBox("Chart - closing cash by year (click a point to inspect)")
        chl = QtWidgets.QVBoxLayout(chart_box)
        self.chart_points = [f for f in self.facts if f.account == "closing_cash"]
        self.series = QtCharts.QLineSeries()
        self.series.setName("Closing cash (XTS)")
        self.series.setPointsVisible(True)
        self.series.setMarkerSize(12)
        for i, f in enumerate(self.chart_points):
            if f.value is not None:  # missing points are gaps, never plotted as zero
                self.series.append(float(i), float(f.value))
        self.series.hovered.connect(self._point_hovered)
        self.series.clicked.connect(self._point_clicked)
        self.chart = QtCharts.QChart()
        self.chart.addSeries(self.series)
        self.chart.legend().setVisible(True)
        self.chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.chart.setTitle("Closing cash, DEMO-CORP, annual, unit XTS (synthetic)")
        ax = QtCharts.QBarCategoryAxis()
        ax.append([f.period_end[:4] for f in self.chart_points])
        ay = QtCharts.QValueAxis()
        ay.setRange(0, 120)  # bars/lines start at zero
        ay.setLabelFormat("%d")
        ay.setTitleText("XTS")
        self.chart.addAxis(ax, Qt.AlignmentFlag.AlignBottom)
        self.chart.addAxis(ay, Qt.AlignmentFlag.AlignLeft)
        self.series.attachAxis(ax)
        self.series.attachAxis(ay)
        self.chart_view = QtCharts.QChartView(self.chart)
        self.chart_view.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.chart_view.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        chl.addWidget(self.chart_view)
        self.tooltip_label = QtWidgets.QLabel("Hover a point to see value, unit and date.")
        self.tooltip_label.setObjectName("chartTooltip")
        chl.addWidget(self.tooltip_label)
        chart_box.setMinimumHeight(300)
        right.addWidget(chart_box)

        insp_box = QtWidgets.QGroupBox("Source inspector")
        il = QtWidgets.QVBoxLayout(insp_box)
        self.inspector = QtWidgets.QTextEdit()
        self.inspector.setReadOnly(True)
        self.inspector.setPlainText("Select a grid row or click a chart point.")
        il.addWidget(self.inspector)
        right.addWidget(insp_box)
        split.addWidget(right)
        right.setSizes([440, 300])
        split.setSizes([760, 580])
        return split

    # ---------- interactions ----------
    def _show_fact(self, f: spike_data.FactRow, via: str) -> None:
        self.current_fact = f
        lines = [
            f"Opened via: {via}",
            f"Fact ID: {f.fact_id}",
            f"Account: {f.account}",
            f"Period end: {f.period_end}",
            f"Value: {f.display_value}",
            f"Unit / currency: {f.unit}   Scale: {f.scale}",
            f"State: {f.state}",
            f"Source file: {f.source_file}",
            f"Source locator: {f.source_locator}",
            f"Source SHA-256: {f.source_sha256}",
        ]
        self.inspector.setPlainText("\n".join(lines))

    def _grid_row_changed(self, current, _previous) -> None:
        if current.isValid():
            self._show_fact(self.facts[current.row()], "data grid")

    def _point_index(self, point: QtCore.QPointF) -> int:
        return max(0, min(len(self.chart_points) - 1, round(point.x())))

    def tooltip_text(self, idx: int) -> str:
        f = self.chart_points[idx]
        return f"Closing cash: {f.display_value} {f.unit} | period end {f.period_end}"

    def _point_hovered(self, point: QtCore.QPointF, state: bool) -> None:
        if state:
            idx = self._point_index(point)
            txt = self.tooltip_text(idx)
            self.tooltip_label.setText(txt)
            QtWidgets.QToolTip.showText(QtGui.QCursor.pos(), txt, self.chart_view)
        else:
            QtWidgets.QToolTip.hideText()

    def _point_clicked(self, point: QtCore.QPointF) -> None:
        self._show_fact(self.chart_points[self._point_index(point)], "chart point click")

    def toggle_theme(self) -> None:
        self.apply_theme("dark" if self.theme_name == "light" else "light")

    def apply_theme(self, name: str) -> None:
        self.theme_name = name
        t = LIGHT if name == "light" else DARK
        app_inst = QtWidgets.QApplication.instance()
        if isinstance(app_inst, QtWidgets.QApplication):
            app_inst.setStyleSheet(stylesheet(t))
        self.theme_btn.setText(
            "Switch to dark theme" if name == "light" else "Switch to light theme"
        )
        self.theme_btn.setChecked(name == "dark")
        self.chart.setBackgroundBrush(QtGui.QBrush(QtGui.QColor(t["surface"])))
        self.chart.setTitleBrush(QtGui.QBrush(QtGui.QColor(t["text"])))
        self.chart.legend().setLabelColor(QtGui.QColor(t["text"]))
        for ax in self.chart.axes():
            ax.setLabelsColor(QtGui.QColor(t["text"]))
            ax.setTitleBrush(QtGui.QBrush(QtGui.QColor(t["text"])))
            ax.setLinePen(QtGui.QPen(QtGui.QColor(t["border"])))
            ax.setGridLineColor(QtGui.QColor(t["border"]))
        self.series.setColor(QtGui.QColor(t["brand"] if name == "light" else t["rose"]))


def peak_rss_kb() -> int | None:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except OSError:
        return None
    return None


def env_record(app: QtWidgets.QApplication) -> dict[str, object]:
    import sqlite3

    import PySide6

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "pyside6": PySide6.__version__,
        "qt": QtCore.qVersion(),
        "sqlite": sqlite3.sqlite_version,
        "qt_platform_plugin": app.platformName(),
        "QT_QPA_PLATFORM": os.environ.get("QT_QPA_PLATFORM", ""),
        "XDG_SESSION_TYPE": os.environ.get("XDG_SESSION_TYPE", ""),
        "WAYLAND_DISPLAY": os.environ.get("WAYLAND_DISPLAY", ""),
        "DISPLAY": os.environ.get("DISPLAY", ""),
    }


def process(app, ms: int = 150) -> None:
    end = time.perf_counter() + ms / 1000
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.01)


def screenshots(app: QtWidgets.QApplication, win: SpikeWindow, out: Path) -> dict[str, str]:
    out.mkdir(parents=True, exist_ok=True)
    shots: dict[str, str] = {}

    def snap(name: str) -> None:
        process(app, 250)
        p = out / f"{name}.png"
        win.grab().save(str(p))
        shots[name] = str(p)

    win.tabs.setCurrentIndex(2)
    snap("01_datadesk_light")
    # grid: select the Missing dividends row to show Missing in grid and inspector
    for i, f in enumerate(win.facts):
        if f.state == "Missing":
            win.grid.selectRow(i)
            win.grid.setCurrentIndex(win.model.index(i, 0))
            break
    snap("02_grid_missing_selected_light")
    # chart: hover + click the 2025 point
    idx = len(win.chart_points) - 1
    pt = win.chart.mapToPosition(
        QtCore.QPointF(idx, float(chart_value(win.chart_points[idx].value))), win.series
    )
    view_pt = win.chart_view.mapFromScene(pt)
    gp = win.chart_view.viewport().mapToGlobal(view_pt)
    QtGui.QCursor.setPos(gp)
    move = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove,
        QtCore.QPointF(view_pt),
        QtCore.QPointF(view_pt),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    app.sendEvent(win.chart_view.viewport(), move)
    win._point_hovered(QtCore.QPointF(idx, float(chart_value(win.chart_points[idx].value))), True)
    QtWidgets.QToolTip.showText(gp + QtCore.QPoint(12, 12), win.tooltip_text(idx), win.chart_view)
    process(app, 300)
    snap("03_chart_tooltip_light")
    tip_pix = None
    for w in app.topLevelWidgets():
        if w.isVisible() and w.metaObject().className() == "QTipLabel":
            tip_pix = w.grab()
    base = win.grab()
    if tip_pix is not None:
        painter = QtGui.QPainter(base)
        rel = win.mapFromGlobal(gp + QtCore.QPoint(12, 12))
        painter.drawPixmap(rel, tip_pix)
        painter.end()
        shots["tooltip_widget_captured"] = "yes"
    else:
        shots["tooltip_widget_captured"] = "no (label under chart used)"
    p = out / "03_chart_tooltip_light.png"
    base.save(str(p))
    QtWidgets.QToolTip.hideText()
    # click: send real mouse press/release through Qt Test to the chart viewport
    from PySide6.QtTest import QTest

    win.inspector.setPlainText("Select a grid row or click a chart point.")
    if hasattr(win, "current_fact"):
        del win.current_fact
    QTest.mouseClick(
        win.chart_view.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        view_pt,
    )
    process(app, 200)
    if (
        getattr(win, "current_fact", None) is not None
        and win.current_fact.account == "closing_cash"
        and win.inspector.toPlainText().startswith("Opened via: chart point click")
    ):
        shots["click_delivery"] = "QTest mouse click delivered to chart point"
    else:
        shots["click_delivery"] = "FAILED: click did not open inspector"
    snap("04_chart_click_opens_inspector_light")
    # Arabic label crop
    process(app, 100)
    r = win.arabic.geometry()
    top_left = win.arabic.mapTo(win, QtCore.QPoint(0, 0))
    crop = win.grab(
        QtCore.QRect(top_left.x() - 8, top_left.y() - 6, r.width() + 16, r.height() + 12)
    )
    crop = crop.scaled(
        crop.width() * 2,
        crop.height() * 2,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    cp = out / "05_arabic_label_light.png"
    crop.save(str(cp))
    shots["05_arabic_label_light"] = str(cp)
    # dark
    win.apply_theme("dark")
    snap("06_datadesk_dark")
    win.apply_theme("light")
    return shots


def chart_value(v: object) -> float:
    """Chart pixel position only; stored value stays Decimal text."""
    from decimal import Decimal

    if not isinstance(v, Decimal):
        raise TypeError("chart point without a numeric value")
    return float(v)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--screenshots")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--report", help="write JSON environment/timing report here")
    ap.add_argument("--screenshot", help="save a PNG of the main window after it is shown")
    ap.add_argument(
        "--hold-ms", type=int, default=0, help="with --smoke: keep the window open this many ms"
    )
    args = ap.parse_args()

    app = QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    workdir = st.temp_workspace()
    db = spike_data.build_workspace(workdir)
    win = SpikeWindow(db)
    win.show()
    process(app, 300)
    startup_s = time.perf_counter() - T0
    report: dict[str, object] = env_record(app)
    report["fonts_loaded"] = win.fonts

    if args.screenshots:
        report["screenshots"] = screenshots(app, win, Path(args.screenshots))
    report["startup_to_shown_seconds"] = round(startup_s, 3)
    report["peak_rss_kb"] = peak_rss_kb()
    if args.screenshot:
        process(app, 300)
        win.grab().save(args.screenshot)
    if args.hold_ms > 0:
        process(app, args.hold_ms)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.smoke or args.screenshots:
        win.close()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
