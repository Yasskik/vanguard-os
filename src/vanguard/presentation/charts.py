"""Flat institutional Private Bank charts (PySide6.QtCharts + crisp QPainter bridges)."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QStackedBarSeries,
    QValueAxis,
)
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from vanguard.application.financials import FinancialsView
from vanguard.domain.engine.results import BridgeStep, ChartDataset
from vanguard.presentation.formula_inspector import inspect

C_BURGUNDY = QColor("#781D35")
C_BRASS = QColor("#C9A24D")
C_GREEN = QColor("#177653")
C_ADVERSE = QColor("#B94B50")
C_SLATE = QColor("#3A5A78")


class BridgeChartWidget(QWidget):
    """Flat vector waterfall/bridge chart for Working Capital and Profit-to-Cash."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = ""
        self._subtitle = ""
        self._steps: list[BridgeStep] = []
        self._dark = False
        self.setMinimumHeight(300)

    def set_data(
        self, title: str, subtitle: str, steps: list[BridgeStep], *, dark: bool = False
    ) -> None:
        self._title = title
        self._subtitle = subtitle
        self._steps = steps
        self._dark = dark
        self.update()

    def paintEvent(self, event: object) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())

        bg = QColor("#1E1D1B") if self._dark else QColor("#FFFFFF")
        ink = QColor("#ECE7DC") if self._dark else QColor("#161A20")
        muted = QColor("#A59E92") if self._dark else QColor("#5A616C")
        rule = QColor("#3A3731") if self._dark else QColor("#E2DACB")

        p.fillRect(QRectF(0, 0, w, h), bg)
        p.setPen(QPen(rule, 1))
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))

        p.setFont(QFont("Libre Baskerville", 11, QFont.Weight.Bold))
        p.setPen(ink)
        p.drawText(QRectF(18, 12, w - 36, 24), Qt.AlignmentFlag.AlignLeft, self._title)

        p.setFont(QFont("Inter", 9))
        p.setPen(muted)
        p.drawText(QRectF(18, 36, w - 36, 18), Qt.AlignmentFlag.AlignLeft, self._subtitle)

        if not self._steps:
            p.drawText(
                QRectF(18, 80, w - 36, 40),
                Qt.AlignmentFlag.AlignCenter,
                "No bridge data available.",
            )
            p.end()
            return

        vals = [abs(s.value) for s in self._steps if s.value is not None]
        max_abs = max(vals) if vals else Decimal(1)
        if max_abs == 0:
            max_abs = Decimal(1)

        top_y = 70.0
        bot_y = h - 66.0
        mid_y = top_y + (bot_y - top_y) * 0.62
        usable_pos = mid_y - top_y - 24.0
        usable_neg = bot_y - mid_y - 16.0

        p.setPen(QPen(rule, 1))
        p.drawLine(32, int(mid_y), int(w - 24), int(mid_y))

        n = len(self._steps)
        slot_w = (w - 64.0) / max(n, 1)
        bar_w = min(68.0, slot_w * 0.56)

        for idx, step in enumerate(self._steps):
            cx = 32.0 + idx * slot_w + slot_w / 2.0
            bx = cx - bar_w / 2.0

            if step.value is None:
                p.setFont(QFont("Inter", 8))
                p.setPen(muted)
                p.drawText(
                    QRectF(bx - 10, mid_y - 18, bar_w + 20, 16),
                    Qt.AlignmentFlag.AlignCenter,
                    "Missing",
                )
            else:
                v = step.value
                ratio = float(abs(v) / max_abs)
                col = (
                    (C_BURGUNDY if v >= 0 else C_ADVERSE)
                    if step.is_total
                    else (C_GREEN if v >= 0 else C_ADVERSE)
                )
                if v >= 0:
                    bh = max(4.0, ratio * usable_pos)
                    rect = QRectF(bx, mid_y - bh, bar_w, bh)
                    lbl_y = mid_y - bh - 18.0
                else:
                    bh = max(4.0, ratio * usable_neg)
                    rect = QRectF(bx, mid_y, bar_w, bh)
                    lbl_y = mid_y + bh + 3.0

                p.fillRect(rect, col)
                p.setFont(QFont("JetBrains Mono", 8, QFont.Weight.Bold))
                p.setPen(ink)
                p.drawText(
                    QRectF(bx - 18, lbl_y, bar_w + 36, 16),
                    Qt.AlignmentFlag.AlignCenter,
                    f"{v:,.0f}",
                )

            p.setFont(QFont("Inter", 8))
            p.setPen(ink)
            p.drawText(
                QRectF(cx - slot_w / 2.0 + 2, bot_y + 6, slot_w - 4, 48),
                Qt.AlignmentFlag.AlignHCenter
                | Qt.AlignmentFlag.AlignTop
                | Qt.TextFlag.TextWordWrap,
                step.label,
            )
        p.end()


class FinancialChartPanel(QWidget):
    """Unified chart panel wired to the single authoritative FinancialsView."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._view: FinancialsView | None = None
        self._dark = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(QLabel("Chart:"))
        self.chart_combo = QComboBox()
        self.chart_combo.addItems(
            [
                "Performance Trend (Revenue, EBIT, Net Income, CFO)",
                "Common-Size Breakdown (% of Revenue)",
                "Working-Capital Bridge (Latest Period)",
                "Profit-to-Cash Bridge (Latest Period)",
            ]
        )
        self.chart_combo.currentIndexChanged.connect(self._on_chart_changed)
        top.addWidget(self.chart_combo, 1)

        self.btn_export_png = QPushButton("Export PNG")
        self.btn_export_png.clicked.connect(self._export_png)
        top.addWidget(self.btn_export_png)

        self.btn_export_csv = QPushButton("Export CSV")
        self.btn_export_csv.clicked.connect(self._export_csv)
        top.addWidget(self.btn_export_csv)
        layout.addLayout(top)

        self.stack = QStackedWidget()
        self.qt_chart_view = QChartView()
        self.qt_chart_view.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.qt_chart_view.setMinimumHeight(320)
        self.bridge_widget = BridgeChartWidget()

        self.stack.addWidget(self.qt_chart_view)
        self.stack.addWidget(self.bridge_widget)
        layout.addWidget(self.stack, 1)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setObjectName("kvKey")
        layout.addWidget(self.meta_lbl)

    def set_view(self, view: FinancialsView, *, dark: bool = False) -> None:
        self._view = view
        self._dark = dark
        self._render_current()

    def _on_chart_changed(self, _idx: int) -> None:
        self._render_current()

    def _style_chart(self, chart: QChart, title: str) -> None:
        bg = QColor("#1E1D1B") if self._dark else QColor("#FFFFFF")
        ink = QColor("#ECE7DC") if self._dark else QColor("#161A20")
        grid = QColor("#3A3731") if self._dark else QColor("#EAE3D6")
        chart.setBackgroundBrush(bg)
        chart.setPlotAreaBackgroundVisible(False)
        chart.setTitle(title)
        chart.setTitleFont(QFont("Libre Baskerville", 10, QFont.Weight.Bold))
        chart.setTitleBrush(ink)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        chart.legend().setLabelColor(ink)
        chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        for ax in chart.axes():
            ax.setLabelsColor(ink)
            ax.setGridLineColor(grid)
            ax.setLinePenColor(grid)

    def _render_bar_dataset(self, ds: ChartDataset, *, stacked: bool = False) -> None:
        chart = QChart()
        series = QStackedBarSeries() if stacked else QBarSeries()
        colors = [C_BURGUNDY, C_BRASS, C_GREEN, C_SLATE]

        x_labels = [pt[0] for pt in ds.series[0].points] if ds.series else []
        y_min = 0.0
        y_max = 1.0
        for idx, s in enumerate(ds.series):
            bset = QBarSet(s.name)
            bset.setColor(colors[idx % len(colors)])
            bset.setBorderColor(colors[idx % len(colors)])
            for _lbl, pt, _ref in s.points:
                val = float(pt) if pt is not None else 0.0
                bset.append(val)
                y_min = min(y_min, val)
                y_max = max(y_max, val)

            def inspect_point(index: int, data: object = s) -> None:
                if self._view is None or index < 0:
                    return
                # Resolve the original immutable dataset point; never use the chart's float.
                from vanguard.domain.engine.results import ChartSeries

                if not isinstance(data, ChartSeries) or index >= len(data.points):
                    return
                pe, val, ref = data.points[index]
                if ds.chart_id == "common_size_is":
                    trace = self._view.statement_traces.get((ref or "", pe, "common_size"))
                else:
                    fact = next((f for f in self._view.facts_by_cell.values() if f.id == ref), None)
                    trace = (
                        self._view.statement_traces.get((fact.account_id or "", pe, "reported"))
                        if fact
                        else None
                    )
                if trace is not None:
                    inspect(self, trace, "N/A" if val is None else str(val))

            bset.clicked.connect(inspect_point)
            series.append(bset)

        chart.addSeries(series)
        axis_x = QBarCategoryAxis()
        axis_x.append(x_labels)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)

        axis_y = QValueAxis()
        axis_y.setRange(y_min * 1.1 if y_min < 0 else 0.0, y_max * 1.18)
        axis_y.setLabelFormat("%.1f%%" if ds.unit == "%" else "%.0f")
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)

        self._style_chart(chart, ds.title)
        self.qt_chart_view.setChart(chart)
        self.stack.setCurrentWidget(self.qt_chart_view)
        self.meta_lbl.setText(
            f"Revisions: {ds.dataset_revision} · Unit: {ds.unit} · Flat 2D · Single axis · Click bar for exact trace · Missing = no bar (not zero)"
        )

    def _render_current(self) -> None:
        if self._view is None:
            return
        idx = self.chart_combo.currentIndex()
        latest = self._view.period_ends[-1] if self._view.period_ends else "—"
        if idx == 0:
            self._render_bar_dataset(self._view.trend_chart, stacked=False)
        elif idx == 1:
            self._render_bar_dataset(self._view.common_size_chart, stacked=True)
        elif idx == 2:
            self.bridge_widget.set_data(
                f"Working-Capital Bridge ({latest})",
                f"{self._view.issuer.legal_name_en} · {self._view.currency} · Prior NWC → Current NWC",
                self._view.wc_bridge,
                dark=self._dark,
            )
            self.stack.setCurrentWidget(self.bridge_widget)
            self.meta_lbl.setText(
                f"Revisions: {', '.join(self._view.revision_ids)} · Currency: {self._view.currency}"
            )
        else:
            self.bridge_widget.set_data(
                f"Profit-to-Cash Bridge ({latest})",
                f"{self._view.issuer.legal_name_en} · {self._view.currency} · Net Income → Operating Cash Flow",
                self._view.profit_to_cash_bridge,
                dark=self._dark,
            )
            self.stack.setCurrentWidget(self.bridge_widget)
            self.meta_lbl.setText(
                f"Revisions: {', '.join(self._view.revision_ids)} · Currency: {self._view.currency}"
            )

    def _export_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Chart PNG", "vanguard_chart.png", "PNG (*.png)"
        )
        if not path:
            return
        cur = self.stack.currentWidget()
        if cur is not None:
            cur.grab().save(path, "PNG")

    def _export_csv(self) -> None:
        if self._view is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Chart Data CSV", "vanguard_chart.csv", "CSV (*.csv)"
        )
        if not path:
            return
        idx = self.chart_combo.currentIndex()
        with Path(path).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if idx in (0, 1):
                ds = self._view.trend_chart if idx == 0 else self._view.common_size_chart
                x_labels = [pt[0] for pt in ds.series[0].points] if ds.series else []
                w.writerow(["series", *x_labels])
                for s in ds.series:
                    w.writerow(
                        [
                            s.name,
                            *[
                                format(pt[1], "f") if pt[1] is not None else "Missing"
                                for pt in s.points
                            ],
                        ]
                    )
            else:
                steps = self._view.wc_bridge if idx == 2 else self._view.profit_to_cash_bridge
                w.writerow(["step", "value", "is_total"])
                for st in steps:
                    w.writerow(
                        [
                            st.label,
                            format(st.value, "f") if st.value is not None else "Missing",
                            st.is_total,
                        ]
                    )
