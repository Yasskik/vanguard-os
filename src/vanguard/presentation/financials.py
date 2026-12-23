"""Financials tab: multi-period statements, ratios, charts, contextual Academy, and Dossier."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.financials import FinancialsView, build_financials_view
from vanguard.domain.engine.registry import FORMULA_REGISTRY
from vanguard.domain.engine.results import MetricResult, MetricStatus
from vanguard.domain.engine.trace import metric_trace
from vanguard.infrastructure.db import connect
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.charts import FinancialChartPanel
from vanguard.presentation.dossier import DossierDialog
from vanguard.presentation.forecast_panel import ForecastPanel
from vanguard.presentation.formula_inspector import bind_cell, enable_table_inspector, inspect

HEADLINE_METRICS = (
    "FS.GROSS_MARGIN",
    "FS.NET_MARGIN",
    "FS.ROE",
    "FS.CURRENT_RATIO",
    "FS.DEBT_TO_EQUITY",
)


def _fmt_val(val: Decimal | None, unit: str = "") -> str:
    if val is None:
        return "—"
    if unit == "%":
        return f"{val:.2f}%"
    if unit == "x":
        return f"{val:.2f}x"
    return f"{val:,.0f}"


class FinancialsPage(QtWidgets.QWidget):
    """Live Financials workstation tab (Level 03)."""

    fact_selected = QtCore.Signal(str)  # fact_id -> Source Inspector
    metric_selected = QtCore.Signal(
        object, object
    )  # (MetricResult, sources_by_id) -> Formula Inspector

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._workspace_dir: Path | None = None
        self._issuer_id: str | None = None
        self._view: FinancialsView | None = None
        self._dark = False
        self._selected_metric_id: str = "FS.ROE"

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # Header row 1: Title + primary actions
        hdr1 = QtWidgets.QHBoxLayout()
        hdr1.setSpacing(8)
        self.title_lbl = QtWidgets.QLabel("Financials")
        self.title_lbl.setObjectName("pageTitle")
        hdr1.addWidget(self.title_lbl, 1)

        self.btn_learn = QtWidgets.QPushButton("Learn Metric")
        self.btn_learn.setObjectName("subtleBtn")
        self.btn_learn.clicked.connect(self._open_selected_lesson)
        hdr1.addWidget(self.btn_learn)

        self.btn_info = QtWidgets.QPushButton("ⓘ Formula")
        self.btn_info.setAccessibleName("Explain selected financial calculation")
        self.btn_info.clicked.connect(lambda: self.open_formula_info(self._selected_metric_id))
        hdr1.addWidget(self.btn_info)

        self.btn_dossier = QtWidgets.QPushButton("Research Dossier")
        self.btn_dossier.setObjectName("primaryBtn")
        self.btn_dossier.clicked.connect(self._open_dossier)
        hdr1.addWidget(self.btn_dossier)
        root.addLayout(hdr1)

        # Header row 2: Basis & Display selectors (always fits at 1024px)
        self._hdr2_widgets: list[QtWidgets.QWidget] = []
        hdr2 = QtWidgets.QHBoxLayout()
        hdr2.setSpacing(8)
        basis_lbl = QtWidgets.QLabel("Basis:")
        self._hdr2_widgets.append(basis_lbl)
        hdr2.addWidget(basis_lbl)
        self.basis_combo = QtWidgets.QComboBox()
        self.basis_combo.addItem("Restated", "restated")
        self.basis_combo.addItem("As-Reported", "as-reported")
        self.basis_combo.currentIndexChanged.connect(self._reload)
        hdr2.addWidget(self.basis_combo)
        self._hdr2_widgets.append(self.basis_combo)

        display_lbl = QtWidgets.QLabel("Display:")
        self._hdr2_widgets.append(display_lbl)
        hdr2.addWidget(display_lbl)
        self.display_combo = QtWidgets.QComboBox()
        self.display_combo.addItem("Reported", "reported")
        self.display_combo.addItem("Common-Size %", "common_size")
        self.display_combo.addItem("YoY Change %", "yoy")
        self.display_combo.currentIndexChanged.connect(self._populate_statements)
        hdr2.addWidget(self.display_combo)
        self._hdr2_widgets.append(self.display_combo)
        hdr2.addStretch(1)
        root.addLayout(hdr2)

        # Stale warning banner (hidden unless upstream corrections marked stale)
        self.stale_banner = QtWidgets.QFrame()
        self.stale_banner.setObjectName("card")
        sb_l = QtWidgets.QHBoxLayout(self.stale_banner)
        sb_l.setContentsMargins(12, 8, 12, 8)
        self.stale_lbl = QtWidgets.QLabel("")
        self.stale_lbl.setWordWrap(True)
        sb_l.addWidget(self.stale_lbl, 1)
        btn_recalc = QtWidgets.QPushButton("Recalculate")
        btn_recalc.clicked.connect(self._reload)
        sb_l.addWidget(btn_recalc)
        self.stale_banner.setVisible(False)
        root.addWidget(self.stale_banner)

        # Headline KPI Ratio cards strip
        self.kpi_row = QtWidgets.QHBoxLayout()
        self._kpi_frames: list[QtWidgets.QFrame] = []
        self.kpi_row.setSpacing(8)
        self._kpi_cards: dict[
            str, tuple[QtWidgets.QLabel, QtWidgets.QLabel, QtWidgets.QPushButton]
        ] = {}
        for mid in HEADLINE_METRICS:
            entry = FORMULA_REGISTRY[mid]
            card = QtWidgets.QFrame()
            card.setObjectName("card")
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(3)

            top_r = QtWidgets.QHBoxLayout()
            nl = QtWidgets.QLabel(entry.name_en)
            nl.setObjectName("kvKey")
            top_r.addWidget(nl, 1)
            btn_l = QtWidgets.QPushButton("?")
            btn_l.setFixedSize(24, 24)
            btn_l.setStyleSheet("padding: 0px; font-weight: 700; font-size: 11px;")
            btn_l.setToolTip(f"Learn about {entry.name_en}")
            btn_l.clicked.connect(lambda _c=False, m=mid: self.open_lesson(m))
            top_r.addWidget(btn_l)
            info = QtWidgets.QPushButton("ⓘ")
            info.setFixedSize(24, 24)
            info.setToolTip(f"Exact calculation for {entry.name_en}")
            info.setAccessibleName(f"Explain {entry.name_en}")
            info.clicked.connect(lambda _c=False, m=mid: self.open_formula_info(m))
            top_r.addWidget(info)
            cl.addLayout(top_r)

            vl = QtWidgets.QLabel("—")
            vl.setObjectName("kpiValue")
            vl.setStyleSheet("font-size: 17px; font-weight: 700;")
            cl.addWidget(vl)

            sl = QtWidgets.QLabel("—")
            sl.setObjectName("kvKey")
            cl.addWidget(sl)

            def _make_click(metric_key: str) -> Callable[[QtGui.QMouseEvent], None]:
                def _handler(_e: QtGui.QMouseEvent) -> None:
                    self._inspect_metric(metric_key)

                return _handler

            card.mousePressEvent = _make_click(mid)  # type: ignore[method-assign]
            self._kpi_cards[mid] = (vl, sl, btn_l)
            self.kpi_row.addWidget(card, 1)
            self._kpi_frames.append(card)
        root.addLayout(self.kpi_row)

        # Inner sub-tabs: Statements | Ratios & Metrics | Charts & Bridges
        self.subtabs = QtWidgets.QTabWidget()
        self.subtabs.setDocumentMode(True)

        # Sub-tab 1: Multi-period statements
        self.stmt_table = QtWidgets.QTableWidget()
        self.stmt_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.stmt_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.stmt_table.cellClicked.connect(self._on_stmt_cell_clicked)
        self.subtabs.addTab(self.stmt_table, "Statements")

        # Sub-tab 2: Full 14-metric ratios table
        self.ratio_table = QtWidgets.QTableWidget()
        self.ratio_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.ratio_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.ratio_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ratio_table.cellClicked.connect(self._on_ratio_row_clicked)
        self.subtabs.addTab(self.ratio_table, "Ratios && Metrics")

        # Sub-tab 3: Charts & Bridges
        self.chart_panel = FinancialChartPanel()
        self.subtabs.addTab(self.chart_panel, "Charts && Bridges")

        # Sub-tab 4: Forecast (Level 04)
        self.forecast_panel = ForecastPanel()
        self.subtabs.addTab(self.forecast_panel, "Forecast")

        # The Basis/Display selectors and historical KPI cards apply to the
        # historical sub-tabs only; hide them on Forecast so the forecast tables
        # keep a usable height in a short/narrow window (e.g. 1024x720).
        self.subtabs.currentChanged.connect(self._on_subtab_changed)

        root.addWidget(self.subtabs, 1)

    def set_workspace(self, db_path: Path, workspace_dir: Path) -> None:
        self._db_path = db_path
        self._workspace_dir = workspace_dir
        self.forecast_panel.set_workspace(db_path)
        self._reload()

    def _on_subtab_changed(self, index: int) -> None:
        historical = self.subtabs.widget(index) is not self.forecast_panel
        for w in (*self._hdr2_widgets, *self._kpi_frames):
            w.setVisible(historical)

    def set_theme(self, theme_name: str) -> None:
        self._dark = theme_name == "dark"
        if self._view is not None:
            self.chart_panel.set_view(self._view, dark=self._dark)

    def select_issuer(self, issuer_id: str) -> None:
        if issuer_id == self._issuer_id and self._view is not None:
            return
        self._issuer_id = issuer_id
        self.forecast_panel.select_issuer(issuer_id)
        self._reload()

    def _reload(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        mode = str(self.basis_combo.currentData() or "restated")
        conn = connect(self._db_path, create=False)
        try:
            self._view = build_financials_view(conn, self._issuer_id, mode=mode, persist_run=True)
        except ValueError:
            self._view = None
            return
        finally:
            conn.close()

        v = self._view
        self.title_lbl.setText(
            f"Financials — {v.issuer.legal_name_en} ({v.issuer.code}) · {v.currency}"
        )
        self.stale_banner.setVisible(v.stale)
        if v.stale:
            self.stale_lbl.setText("STALE NOTICE: " + "; ".join(v.stale_reasons))

        # Populate KPI cards
        for mid, (vl, sl, _btn) in self._kpi_cards.items():
            m = v.latest_metrics.get(mid)
            if m is None:
                vl.setText("N/A")
                sl.setText("No data")
            else:
                vl.setText(m.format_display())
                sl.setText(f"{m.period_end} · {m.status.value}")

        self._populate_statements()
        self._populate_ratios()
        self.chart_panel.set_view(v, dark=self._dark)

        # Auto-inspect latest ROE or first available metric
        if self._selected_metric_id in v.latest_metrics:
            self._inspect_metric(self._selected_metric_id)

    def _populate_statements(self) -> None:
        v = self._view
        if v is None:
            return
        display = str(self.display_combo.currentData() or "reported")
        periods = v.period_ends
        self.stmt_table.clear()
        self.stmt_table.setColumnCount(2 + len(periods))
        self.stmt_table.setHorizontalHeaderLabels(["Statement", "Line Item", *periods])
        self.stmt_table.setRowCount(len(v.statement_rows))

        for r_idx, srow in enumerate(v.statement_rows):
            kind_lbl = srow.statement_kind.replace("_", " ").title()
            it_k = QtWidgets.QTableWidgetItem(kind_lbl)
            it_n = QtWidgets.QTableWidgetItem(srow.label_en)
            if srow.is_total:
                f = it_n.font()
                f.setBold(True)
                it_n.setFont(f)
            self.stmt_table.setItem(r_idx, 0, it_k)
            self.stmt_table.setItem(r_idx, 1, it_n)

            for c_idx, pe in enumerate(periods):
                if display == "common_size":
                    val = srow.common_size_by_period.get(pe)
                    txt = (
                        f"{val:.2f}%"
                        if val is not None
                        else (
                            srow.states_by_period[pe].value
                            if pe in srow.states_by_period
                            else "Missing"
                        )
                    )
                elif display == "yoy":
                    val = srow.yoy_by_period.get(pe)
                    txt = f"{val:+.2f}%" if val is not None else ("—" if c_idx == 0 else "N/A")
                else:
                    val = srow.values_by_period.get(pe)
                    txt = (
                        _fmt_val(val)
                        if val is not None
                        else (
                            srow.states_by_period[pe].value
                            if pe in srow.states_by_period
                            else "Missing"
                        )
                    )

                item = QtWidgets.QTableWidgetItem(txt)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if srow.is_total:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                if txt in {"Missing", "NotApplicable", "Unreadable", "N/A", "—"}:
                    item.setForeground(QtGui.QColor("#7A7368"))
                trace = v.statement_traces.get((srow.account_id, pe, display))
                if trace is not None:
                    bind_cell(item, trace)
                self.stmt_table.setItem(r_idx, 2 + c_idx, item)

        enable_table_inspector(self.stmt_table, lambda: self._db_path)
        self.stmt_table.resizeColumnsToContents()
        self.stmt_table.horizontalHeader().setStretchLastSection(True)

    def _populate_ratios(self) -> None:
        v = self._view
        if v is None:
            return
        periods = v.period_ends
        mids = [k for k in FORMULA_REGISTRY if k.startswith("FS.")]
        self.ratio_table.clear()
        self.ratio_table.setColumnCount(3 + len(periods))
        self.ratio_table.setHorizontalHeaderLabels(
            ["Metric", "Category", *periods, "Latest Status"]
        )
        self.ratio_table.setRowCount(len(mids))

        for r_idx, mid in enumerate(mids):
            entry = FORMULA_REGISTRY[mid]
            it_m = QtWidgets.QTableWidgetItem(entry.name_en)
            it_m.setData(Qt.ItemDataRole.UserRole, mid)
            self.ratio_table.setItem(r_idx, 0, it_m)
            self.ratio_table.setItem(r_idx, 1, QtWidgets.QTableWidgetItem(entry.category))

            for c_idx, pe in enumerate(periods):
                m = v.metrics_by_period.get(pe, {}).get(mid)
                txt = m.format_display() if m else "N/A"
                it = QtWidgets.QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if m is not None:
                    bind_cell(it, metric_trace(m))
                self.ratio_table.setItem(r_idx, 2 + c_idx, it)

            lm = v.latest_metrics.get(mid)
            st = lm.status.value if lm else "N/A"
            it_st = QtWidgets.QTableWidgetItem(st)
            if lm and lm.status == MetricStatus.READY:
                it_st.setForeground(QtGui.QColor("#177653"))
            elif lm and lm.status == MetricStatus.BLOCKED:
                it_st.setForeground(QtGui.QColor("#B94B50"))
            self.ratio_table.setItem(r_idx, 2 + len(periods), it_st)

        enable_table_inspector(self.ratio_table, lambda: self._db_path)
        self.ratio_table.resizeColumnsToContents()
        self.ratio_table.horizontalHeader().setStretchLastSection(True)

    def _on_stmt_cell_clicked(self, row: int, col: int) -> None:
        if self._view is None or col < 2:
            return
        pe_idx = col - 2
        if row >= len(self._view.statement_rows) or pe_idx >= len(self._view.period_ends):
            return
        acct = self._view.statement_rows[row].account_id
        pe = self._view.period_ends[pe_idx]
        fact = self._view.facts_by_cell.get((acct, pe))
        if fact is not None:
            self.fact_selected.emit(fact.id)

    def _on_ratio_row_clicked(self, row: int, _col: int) -> None:
        if self._view is not None and 2 <= _col < 2 + len(self._view.period_ends):
            mid_item = self.ratio_table.item(row, 0)
            if mid_item is not None:
                mid = str(mid_item.data(Qt.ItemDataRole.UserRole) or "")
                m = self._view.metrics_by_period.get(self._view.period_ends[_col - 2], {}).get(mid)
                if m is not None:
                    self.metric_selected.emit(m, self._view.sources_by_id)
                    return
        item = self.ratio_table.item(row, 0)
        if item is None:
            return
        mid = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if mid:
            self._inspect_metric(mid)

    def _inspect_metric(self, metric_id: str) -> None:
        if self._view is None:
            return
        self._selected_metric_id = metric_id
        m = self._view.latest_metrics.get(metric_id)
        if m is not None:
            self.metric_selected.emit(m, self._view.sources_by_id)
            # Also trigger Source Inspector for the first operand with a fact_id
            for op in m.operands:
                if op.fact_id:
                    self.fact_selected.emit(op.fact_id)
                    break

    def open_formula_info(self, metric_id: str) -> None:
        if self._view is None:
            return
        result = self._view.latest_metrics.get(metric_id)
        if result is None:
            return
        self._inspect_metric(metric_id)
        inspect(
            self, metric_trace(result), result.format_display(), self._db_path, self.open_lesson
        )

    def _open_selected_lesson(self) -> None:
        self.open_lesson(self._selected_metric_id)

    def open_lesson(self, metric_id: str) -> None:
        if self._db_path is None:
            return
        live_res: MetricResult | None = (
            self._view.latest_metrics.get(metric_id) if self._view else None
        )
        conn = connect(self._db_path, create=False)
        try:
            dlg = AcademyLessonDialog(conn, metric_id, live_result=live_res, parent=self)
            dlg.exec()
        finally:
            conn.close()

    def _open_dossier(self) -> None:
        if self._db_path is None or self._workspace_dir is None or self._view is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            dlg = DossierDialog(conn, self._workspace_dir, self._view, parent=self)
            dlg.exec()
        finally:
            conn.close()
