"""Credit charts — QtCharts, Private Bank flat look (no gradients)."""

from __future__ import annotations

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QLineSeries,
    QValueAxis,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from vanguard.application.credit import CreditCharts, CreditChartSeries

C_BURGUNDY = QColor("#781D35")
C_BRASS = QColor("#C9A24D")
C_GREEN = QColor("#177653")
C_SLATE = QColor("#3A5A78")
C_ADVERSE = QColor("#B94B50")
C_IVORY = QColor("#FBF8F1")


class CreditChartsPanel(QWidget):
    """Four credit charts selectable via combo: balance, maturities, DSCR, cash vs DS."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._charts: CreditCharts | None = None
        self._dark = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        top = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.addItems(
            [
                "Loan balance over time",
                "Debt maturities by year",
                "DSCR path by scenario",
                "Cash versus debt service",
            ]
        )
        self.combo.currentIndexChanged.connect(self._render)
        top.addWidget(self.combo, 1)
        root.addLayout(top)
        self.view = QChartView()
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Shrink the chart to the height the window gives it (down to a readable
        # floor) instead of forcing the Credit page taller than the viewport,
        # which pushed the x-axis labels and legend out of view at 1024x768.
        # Below the floor the page scroll area still reaches them.
        self.view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.view.setMinimumHeight(180)
        root.addWidget(self.view, 1)
        self.meta = QLabel("")
        self.meta.setObjectName("kvKey")
        self.meta.setWordWrap(True)
        root.addWidget(self.meta)

    def set_theme(self, dark: bool) -> None:
        self._dark = dark
        self._render()

    def set_charts(self, charts: CreditCharts | None) -> None:
        self._charts = charts
        self._render()

    def _style(self, chart: QChart, title: str) -> None:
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

    def _bar(self, series_data: CreditChartSeries, color: QColor) -> QChart:
        chart = QChart()
        bars = QBarSeries()
        bset = QBarSet(series_data.series_name or series_data.title)
        bset.setColor(color)
        bset.setBorderColor(color)
        cats: list[str] = []
        y_min = 0.0
        y_max = 1.0
        for cat, val in zip(series_data.categories, series_data.values, strict=False):
            cats.append(cat)
            # Missing stays a visual gap: append 0 but track separately in meta
            f = float(val) if val is not None else 0.0
            bset.append(f)
            y_min = min(y_min, f)
            y_max = max(y_max, f)
        bars.append(bset)
        chart.addSeries(bars)
        axis_x = QBarCategoryAxis()
        axis_x.append(cats)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        bars.attachAxis(axis_x)
        axis_y = QValueAxis()
        lo = y_min * 1.1 if y_min < 0 else 0.0
        hi = y_max * 1.18 if y_max else 1.0
        axis_y.setRange(lo, hi)
        if series_data.unit == "x":
            axis_y.setLabelFormat("%.2f")
        else:
            axis_y.setLabelFormat("%.0f")
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        bars.attachAxis(axis_y)
        self._style(chart, series_data.title)
        return chart

    def _multi_bar(
        self, a: CreditChartSeries, b: CreditChartSeries, ca: QColor, cb: QColor
    ) -> QChart:
        chart = QChart()
        bars = QBarSeries()
        sa = QBarSet(a.series_name)
        sa.setColor(ca)
        sa.setBorderColor(ca)
        sb = QBarSet(b.series_name)
        sb.setColor(cb)
        sb.setBorderColor(cb)
        cats = list(a.categories)
        y_min = 0.0
        y_max = 1.0
        for i, _cat in enumerate(cats):
            va = a.values[i] if i < len(a.values) else None
            vb = b.values[i] if i < len(b.values) else None
            fa = float(va) if va is not None else 0.0
            fb = float(vb) if vb is not None else 0.0
            sa.append(fa)
            sb.append(fb)
            y_min = min(y_min, fa, fb)
            y_max = max(y_max, fa, fb)
        bars.append(sa)
        bars.append(sb)
        chart.addSeries(bars)
        axis_x = QBarCategoryAxis()
        axis_x.append(cats)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        bars.attachAxis(axis_x)
        axis_y = QValueAxis()
        axis_y.setRange(0.0 if y_min >= 0 else y_min * 1.1, y_max * 1.18 if y_max else 1.0)
        axis_y.setLabelFormat("%.0f")
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        bars.attachAxis(axis_y)
        self._style(chart, a.title)
        return chart

    def _line(self, series_data: CreditChartSeries, color: QColor) -> QChart:
        chart = QChart()
        line = QLineSeries()
        line.setName(series_data.series_name or series_data.title)
        pen = QPen(color)
        pen.setWidth(2)
        line.setPen(pen)
        cats = list(series_data.categories)
        y_min = 0.0
        y_max = 1.0
        for i, val in enumerate(series_data.values):
            if val is None:
                continue
            f = float(val)
            line.append(float(i), f)
            y_min = min(y_min, f)
            y_max = max(y_max, f)
        chart.addSeries(line)
        axis_x = QBarCategoryAxis()
        axis_x.append(cats)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        line.attachAxis(axis_x)
        axis_y = QValueAxis()
        lo = 0.0 if y_min >= 0 else y_min * 1.1
        hi = y_max * 1.18 if y_max else 1.0
        axis_y.setRange(lo, hi)
        axis_y.setLabelFormat("%.2f" if series_data.unit == "x" else "%.0f")
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        line.attachAxis(axis_y)
        self._style(chart, series_data.title)
        return chart

    def _render(self, *_args: object) -> None:
        ch = self._charts
        if ch is None:
            empty = QChart()
            self._style(empty, "No credit chart data")
            self.view.setChart(empty)
            self.meta.setText("Enter a facility schedule to populate charts.")
            return
        idx = self.combo.currentIndex()
        if idx == 0:
            chart = self._line(ch.loan_balance, C_BURGUNDY)
            miss = sum(1 for v in ch.loan_balance.values if v is None)
        elif idx == 1:
            chart = self._bar(ch.debt_maturities, C_BRASS)
            miss = sum(1 for v in ch.debt_maturities.values if v is None)
        elif idx == 2:
            chart = self._line(ch.dscr_path, C_GREEN)
            miss = sum(1 for v in ch.dscr_path.values if v is None)
        else:
            a, b = ch.cash_vs_debt
            chart = self._multi_bar(a, b, C_BURGUNDY, C_SLATE)
            miss = sum(1 for v in a.values if v is None) + sum(1 for v in b.values if v is None)
        self.view.setChart(chart)
        self.meta.setText(
            f"Private Bank flat charts · Missing points skipped as gaps ({miss}) · "
            "No gradients · DSCR display 2 dp"
        )
