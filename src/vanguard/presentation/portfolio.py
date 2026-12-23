"""Offline cash-equity workstation with explicit posting, valuation and formula trace dialogs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal
from functools import partial
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from PySide6 import QtCore, QtGui
from PySide6 import QtWidgets as W
from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QScatterSeries,
)

from vanguard.application import portfolio as svc
from vanguard.domain.engine.market import ResearchValue, decimal_value, iso_day
from vanguard.domain.engine.portfolio import (
    EXTERNAL,
    KINDS,
    CalculationTrace,
    Event,
    Instrument,
    Ledger,
    Portfolio,
    TraceOperand,
    Valuation,
    replay,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace_adapters import portfolio_trace
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.portfolio_pdf import write_portfolio_pdf
from vanguard.infrastructure.repositories import companies_repo, market_repo, portfolio_repo
from vanguard.presentation.formula_inspector import inspect, inspect_snapshot
from vanguard.presentation.market import (
    _axis,
    _button,
    _combo,
    _dialog_fields,
    _label,
    _style_chart,
    _table,
    _value,
)

INVALID = (ValueError, sqlite3.Error, ArithmeticError, OSError)


def _fill(table: W.QTableWidget, rows: list[list[str]]) -> None:
    table.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            item = W.QTableWidgetItem(text)
            item.setToolTip(text)
            table.setItem(i, j, item)


class PortfolioPage(W.QWidget):
    value_selected = QtCore.Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.db_path: Path | None = None
        self.sample_mode = False
        self.theme = "light"
        self.p: Portfolio | None = None
        self.ledger: Ledger | None = None
        self.val: Valuation | None = None
        self.traces: dict[str, CalculationTrace] = {}
        self.event_rows: list[Event] = []
        self.held_ids: list[str] = []
        self.snapshot_rows: list[portfolio_repo.Snapshot] = []
        self.labels: dict[str, str] = {}
        self.history: list[tuple[str, Decimal | None]] = []
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        top = W.QHBoxLayout()
        self.select = W.QComboBox()
        self.select.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.select.setMinimumContentsLength(12)
        top.addWidget(self.select, 1)
        top.addWidget(_button("New portfolio", self.new_portfolio))
        top.addWidget(_button("Register asset", self.register))
        layout.addLayout(top)
        dates = W.QHBoxLayout()
        self.start = W.QLineEdit(date.today().isoformat())
        self.start.setMaximumWidth(110)
        self.end = W.QLineEdit(date.today().isoformat())
        self.end.setMaximumWidth(110)
        dates.addWidget(W.QLabel("From"))
        dates.addWidget(self.start)
        dates.addWidget(W.QLabel("As of"))
        dates.addWidget(self.end)
        dates.addWidget(_button("Refresh", self.refresh))
        dates.addStretch()
        layout.addLayout(dates)
        self.context = _label("No portfolio selected", "kvKey")
        layout.addWidget(self.context)
        self.tabs = W.QTabWidget()
        layout.addWidget(self.tabs, 1)
        overview = W.QWidget()
        self.tabs.addTab(overview, "Overview")
        ol = W.QVBoxLayout(overview)
        metrics = W.QGridLayout()
        self.metric_labels: dict[str, W.QLabel] = {}
        for j, (key, label) in enumerate(
            (
                ("PF.NAV", "Complete NAV"),
                ("PF.PNL", "Total P&L"),
                ("PF.FLOWS", "Net external flows"),
                ("PF.TWR", "Exact TWR"),
            )
        ):
            box = W.QFrame()
            box.setObjectName("inspector")
            bl = W.QVBoxLayout(box)
            bl.setContentsMargins(6, 4, 6, 4)
            head = W.QHBoxLayout()
            head.addWidget(_label(label, "kvKey"), 1)
            btn = _button("ⓘ", partial(self.show_trace, key))
            btn.setMaximumWidth(32)
            btn.setAccessibleName(f"Explain {label}")
            head.addWidget(btn)
            bl.addLayout(head)
            v = _label("N/A", "panelTitle")
            self.metric_labels[key] = v
            bl.addWidget(v)
            metrics.addWidget(box, j // 2, j % 2)
        ol.addLayout(metrics)
        self.summary = _label("No portfolio selected", "kvKey")
        ol.addWidget(self.summary)
        self.holdings = _table(
            [
                "Security",
                "Units",
                "Average cost",
                "Cost basis",
                "Price",
                "Price date",
                "Base value",
                "Unrealized (local)",
                "Status",
            ]
        )
        self.holdings.cellClicked.connect(self.inspect_holding)
        self.holdings.setAlternatingRowColors(False)
        self.holdings.setMinimumHeight(100)
        self.holdings.setColumnWidth(0, 125)
        ol.addWidget(self.holdings, 2)
        row = W.QHBoxLayout()
        row.addWidget(_button("ⓘ Holding formula", self.holding_formula))
        self.chart_kind = _combo([("Allocation", "allocation"), ("Dated NAV", "nav")])
        self.chart_kind.currentIndexChanged.connect(self.render_chart)
        row.addWidget(self.chart_kind, 1)
        ol.addLayout(row)
        self.chart = QChartView()
        self.chart.setMinimumHeight(145)
        ol.addWidget(self.chart, 2)

        ledger_tab = W.QWidget()
        self.tabs.addTab(ledger_tab, "Ledger")
        ll = W.QVBoxLayout(ledger_tab)
        actions = W.QHBoxLayout()
        for name, fn in [
            ("New event", self.new_event),
            ("Reverse", self.reverse),
            ("Import CSV", self.import_csv),
            ("Export CSV", self.export_csv),
        ]:
            actions.addWidget(_button(name, fn))
        ll.addLayout(actions)
        self.events = _table(
            [
                "ID",
                "Date",
                "Seq",
                "Type",
                "Cash / units",
                "Price",
                "Fee",
                "Currency",
                "Status",
                "Source",
            ]
        )
        self.events.setAlternatingRowColors(False)
        self.events.cellClicked.connect(self.inspect_event)
        ll.addWidget(self.events, 2)
        row = W.QHBoxLayout()
        row.addWidget(_button("ⓘ Trade trace", self.trade_formula))
        row.addWidget(_button("Record flow boundary", self.flow_boundary))
        row.addStretch()
        ll.addLayout(row)
        self.cash = _table(["Currency / regime", "Balance", "Realized", "Dividends", "Fees / tax"])
        self.cash.setAlternatingRowColors(False)
        ll.addWidget(self.cash, 1)
        self.event_detail = _label(
            "Select a ledger row; all corrections retain the original event.", "kvKey"
        )
        ll.addWidget(self.event_detail)

        rec = W.QWidget()
        self.tabs.addTab(rec, "Reconcile")
        rl = W.QVBoxLayout(rec)
        rl.addWidget(
            _label("Compare dated ledger balances with an independently supplied statement.")
        )
        rl.addWidget(_button("Record statement line", self.new_reconciliation))
        self.reconciliation = _table(
            ["Date", "Kind", "Identifier", "Statement", "Ledger", "Difference", "Matched", "Source"]
        )
        self.reconciliation.setAlternatingRowColors(False)
        rl.addWidget(self.reconciliation, 1)
        self.rec_summary = _label("No statement entered", "kvKey")
        rl.addWidget(self.rec_summary)
        perf = W.QWidget()
        self.tabs.addTab(perf, "Performance")
        pl = W.QVBoxLayout(perf)
        self.benchmark = W.QComboBox()
        self.benchmark.addItem("No benchmark", "")
        row = W.QHBoxLayout()
        row.addWidget(W.QLabel("Benchmark"))
        row.addWidget(self.benchmark, 1)
        row.addWidget(_button("Compare", self.refresh))
        pl.addLayout(row)
        self.perf_summary = _label("Exact TWR requires verified flow valuations.", "kvKey")
        pl.addWidget(self.perf_summary)
        row = W.QHBoxLayout()
        row.addWidget(_button("ⓘ TWR", lambda: self.show_trace("PF.TWR")))
        row.addWidget(_button("ⓘ Benchmark", lambda: self.show_trace("PF.BENCHMARK")))
        row.addStretch()
        pl.addLayout(row)
        self.flow_table = _table(
            ["Date", "ID", "External flow", "Currency", "Before NAV", "After NAV", "Source"]
        )
        self.flow_table.setAlternatingRowColors(False)
        pl.addWidget(self.flow_table, 1)
        self.risk_table = _table(["Dimension", "Exposure", "Base value", "Share"])
        self.risk_table.setAlternatingRowColors(False)
        risk_tab = W.QWidget()
        self.tabs.addTab(risk_tab, "Risk")
        risk_layout = W.QVBoxLayout(risk_tab)
        self.risk_summary = _label("No comparable valuations", "kvKey")
        risk_layout.addWidget(self.risk_summary)
        risk_layout.addWidget(
            _button("ⓘ Observed drawdown", lambda: self.show_trace("PF.DRAWDOWN"))
        )
        risk_layout.addWidget(self.risk_table, 1)
        self.monthly_table = _table(["Calendar month", "Exact TWR"])
        self.monthly_table.setAlternatingRowColors(False)
        risk_layout.addWidget(self.monthly_table, 1)
        self.history_table = _table(["Date", "Complete NAV", "Coverage"])
        self.history_table.setAlternatingRowColors(False)
        pl.addWidget(self.history_table, 1)
        reports = W.QWidget()
        self.tabs.addTab(reports, "Reports")
        rep = W.QVBoxLayout(reports)
        row = W.QHBoxLayout()
        row.addWidget(_button("Freeze snapshot", self.freeze))
        row.addWidget(_button("Export selected", self.export_snapshot))
        row.addWidget(_button("ⓘ Saved traces", self.inspect_saved_traces))
        row.addStretch()
        rep.addLayout(row)
        self.reports = _table(["Date", "ID", "SHA-256", "Model"])
        self.reports.setAlternatingRowColors(False)
        rep.addWidget(self.reports, 1)
        rep.addWidget(
            _label(
                "Frozen JSON, CSV result trace and PDF are exported from the same immutable snapshot.",
                "kvKey",
            )
        )
        self.message = _label("Offline · no execution or broker connection.", "kvKey")
        self.message.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.message)
        self.select.currentIndexChanged.connect(self.refresh)

    def _conn(self) -> sqlite3.Connection:
        if self.db_path is None:
            raise ValueError("No workspace")
        return connect(self.db_path, create=False)

    def _require(self) -> Portfolio:
        if self.p is None:
            raise ValueError("Select or create a portfolio")
        return self.p

    def _error(self, exc: Exception) -> None:
        self.message.setText(str(exc)[:500])
        self.message.setToolTip(str(exc))

    def set_workspace(self, db: Path, sample_mode: bool) -> None:
        switched = self.db_path != db
        self.db_path = db
        self.sample_mode = sample_mode
        if switched:
            self.start.setText("2025-12-27" if sample_mode else date.today().isoformat())
            self.end.setText("2025-12-30" if sample_mode else date.today().isoformat())
        self.load()

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.render_chart()

    def load(self) -> None:
        if self.db_path is None:
            return
        try:
            old = self.select.currentData()
            with closing(self._conn()) as conn:
                portfolios = portfolio_repo.list_portfolios(conn)
                definitions = market_repo.list_series(conn, macro_only=True)
            self.select.blockSignals(True)
            self.select.clear()
            for p in portfolios:
                self.select.addItem(p.name, p.id)
            ix = self.select.findData(old)
            if ix >= 0:
                self.select.setCurrentIndex(ix)
            self.select.blockSignals(False)
            old_b = self.benchmark.currentData()
            self.benchmark.clear()
            self.benchmark.addItem("No benchmark", "")
            for s in definitions:
                if s.kind == "benchmark":
                    self.benchmark.addItem(s.name, s.id)
            ix = self.benchmark.findData(old_b)
            if ix >= 0:
                self.benchmark.setCurrentIndex(ix)
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def clear(self) -> None:
        self.p = None
        self.val = None
        self.ledger = None
        self.traces = {}
        self.event_rows = []
        self.snapshot_rows = []
        self.history = []
        for t in (
            self.holdings,
            self.events,
            self.cash,
            self.reconciliation,
            self.flow_table,
            self.history_table,
            self.reports,
            self.risk_table,
            self.monthly_table,
        ):
            t.setRowCount(0)
        for lbl in self.metric_labels.values():
            lbl.setText("N/A")
        self.context.setText("No portfolio selected")
        self.summary.setText("Create a portfolio to begin.")
        self.perf_summary.setText("No performance data.")
        self.render_chart()

    def refresh(self, *_args: object) -> None:
        if self.db_path is None or not self.select.currentData():
            self.clear()
            return
        try:
            with closing(self._conn()) as conn:
                p = portfolio_repo.get_portfolio(conn, str(self.select.currentData()))
                end = self.end.text()
                start = self.start.text()
                iso_day(end)
                iso_day(start)
                if iso_day(end) > date.today() or iso_day(start) > iso_day(end):
                    raise ValueError("Invalid or future valuation dates")
                self.p = p
                self.ledger, self.val = svc.build_valuation(conn, p, end)
                self.traces = {
                    t.metric: t for t in (self.val.nav, self.val.external_flows, self.val.pnl)
                }
                if start < end:
                    self.traces["PF.TWR"] = svc.performance(conn, p, start, end)
                    b = str(self.benchmark.currentData() or "")
                    if b:
                        self.traces["PF.BENCHMARK"] = svc.benchmark_return(conn, p, b, start, end)
                self.event_rows = portfolio_repo.events(conn, p.id, end)
                inst = portfolio_repo.instruments(conn, p.id)
                self.labels = {}
                for i in inst:
                    sec = companies_repo.get_security(conn, i.security_id)
                    issuer = companies_repo.get_issuer(conn, sec.issuer_id)
                    self.labels[i.security_id] = f"{issuer.code} · {issuer.legal_name_en}"
                self.paint_overview()
                self.paint_ledger()
                rec = svc.reconcile(conn, p)
                _fill(
                    self.reconciliation,
                    [
                        [
                            r.record.effective,
                            r.record.kind,
                            self.labels.get(r.record.key, r.record.key),
                            str(r.record.expected_text),
                            str(r.actual),
                            str(r.difference),
                            "Yes" if r.matched else "Review",
                            r.record.source,
                        ]
                        for r in rec
                    ],
                )
                self.rec_summary.setText(
                    f"{sum(r.matched for r in rec)} / {len(rec)} recorded statement lines match"
                )
                boundaries = portfolio_repo.boundaries(conn, p.id)
                _fill(
                    self.flow_table,
                    [
                        [
                            f.date,
                            f.event_id,
                            str(f.amount),
                            f.currency[0],
                            boundaries[f.event_id].before_text
                            if f.event_id in boundaries
                            else "N/A",
                            boundaries[f.event_id].after_text
                            if f.event_id in boundaries
                            else "N/A",
                            boundaries[f.event_id].source
                            if f.event_id in boundaries
                            else "Not supplied",
                        ]
                        for f in self.ledger.flows
                    ],
                )
                self.history, dd = svc.nav_history(conn, p, start, end)
                self.traces["PF.DRAWDOWN"] = dd
                allocation = svc.exposures(conn, p, self.val, self.ledger)
                _fill(
                    self.risk_table,
                    [
                        [r.dimension, r.label, _value(r.value), _value(r.share, "fraction")]
                        for r in allocation
                    ],
                )
                issuers = [r for r in allocation if r.dimension == "Issuer" and r.label != "Cash"]
                largest = max((r.share for r in issuers), default=None)
                cash_share = next(
                    (
                        r.share
                        for r in allocation
                        if r.dimension == "Asset class" and r.label == "Cash"
                    ),
                    None,
                )
                self.risk_summary.setText(
                    f"Largest issuer {_value(largest, 'fraction')} · cash {_value(cash_share, 'fraction')} · sampled NAV drawdown {_value(dd.value, 'fraction')} · volatility N/A (no return-frequency assumption)"
                )
                self.risk_summary.setToolTip(dd.text())
                _fill(
                    self.monthly_table,
                    [
                        [month, _value(ret, "fraction")]
                        for month, ret in svc.monthly_returns(conn, p, start, end)
                    ],
                )
                _fill(
                    self.history_table,
                    [
                        [day, _value(v), "Complete" if v is not None else "N/A / coverage gap"]
                        for day, v in self.history
                    ],
                )
                twr = self.traces.get("PF.TWR")
                bench = self.traces.get("PF.BENCHMARK")
                self.perf_summary.setText(
                    f"TWR: {_value(twr.value, 'fraction') if twr else 'N/A'} | "
                    f"Benchmark: {_value(bench.value, 'fraction') if bench else 'Not selected'} | "
                    "Return is not a forecast. Before/after external flows must be independently sourced."
                    + (f"\n{'; '.join(twr.warnings)[:300]}" if twr and twr.warnings else "")
                )
                self.snapshot_rows = portfolio_repo.snapshots(conn, p.id)
                _fill(
                    self.reports,
                    [
                        [r.as_of, r.id, r.sha256, str(json.loads(r.body_json)["model_version"])]
                        for r in self.snapshot_rows
                    ],
                )
            self.render_chart()
        except INVALID as exc:
            self.clear()
            self._error(exc)

    def paint_overview(self) -> None:
        p = self._require()
        v = self.val
        assert v is not None
        self.context.setText(
            f"{p.workspace_kind.upper()} · {p.account} · {p.base_currency} / {p.base_regime} · Weighted average · {p.max_age}d freshness"
        )
        for key, lbl in self.metric_labels.items():
            t = self.traces.get(key)
            lbl.setText(_value(t.value, t.unit) if t else "N/A")
            if t:
                lbl.setToolTip(t.text())
        self.summary.setText(
            f"{v.nav.status.value} · covered amount {_value(v.covered_amount)} {p.base_currency} · {len(v.issues)} issue(s)"
        )
        self.summary.setToolTip("\n".join(v.issues))
        self.held_ids = [h.holding.security_id for h in v.holdings]
        _fill(
            self.holdings,
            [
                [
                    self.labels.get(h.holding.security_id, h.holding.security_id),
                    _value(h.holding.quantity),
                    _value(h.holding.average_cost),
                    _value(h.holding.basis),
                    _value(h.mark.price),
                    h.mark.date or "N/A",
                    _value(h.base_value),
                    _value(h.unrealized),
                    h.mark.status.value + " · " + h.mark.reason,
                ]
                for h in v.holdings
            ],
        )

    def paint_ledger(self) -> None:
        assert self.ledger is not None
        _fill(
            self.events,
            [
                [
                    e.id,
                    e.effective,
                    str(e.sequence),
                    e.kind,
                    e.quantity_text or e.amount_text or "—",
                    e.price_text or "—",
                    e.fee_text,
                    f"{e.currency} / {e.regime}",
                    ("Reversed" if e.id in self.ledger.reversed_ids else e.state),
                    e.source,
                ]
                for e in self.event_rows
            ],
        )
        l = self.ledger
        _fill(
            self.cash,
            [
                [
                    f"{k[0]} / {k[1]}",
                    _value(l.cash.get(k, Decimal(0))),
                    _value(l.realized.get(k, Decimal(0))),
                    _value(l.income.get(k, Decimal(0))),
                    _value(l.expenses.get(k, Decimal(0))),
                ]
                for k in sorted(set(l.cash) | set(l.realized) | set(l.income) | set(l.expenses))
            ],
        )

    def inspect_event(self, row: int, _col: int) -> None:
        if 0 <= row < len(self.event_rows):
            e = self.event_rows[row]
            self.event_detail.setText(
                f"{e.id}: {e.kind} · {e.effective} / {e.sequence} · {e.source} · {e.note}"
            )
            self.event_detail.setToolTip(str(e))

    def inspect_holding(self, row: int, _col: int) -> None:
        if self.val is None or not 0 <= row < len(self.val.holdings):
            return
        h = self.val.holdings[row]
        trace = self.holding_trace(h.holding.security_id)
        self.value_selected.emit(
            ResearchValue(
                trace.metric,
                trace.value,
                trace.unit,
                trace.status,
                trace.substitution,
                trace.input_ids,
                " | ".join(trace.warnings),
                trace_operands=portfolio_trace(trace).nodes[:-1],
                trace_date=trace.as_of,
            )
        )

    def holding_trace(self, sid: str) -> CalculationTrace:
        if self.val is None:
            raise ValueError("No valuation")
        h = next(h for h in self.val.holdings if h.holding.security_id == sid)
        return CalculationTrace(
            "PF.WAC",
            "remaining cost basis / remaining units",
            f"{h.holding.basis}/{h.holding.quantity}",
            h.holding.average_cost,
            h.holding.currency[0] + "/share",
            MetricStatus.READY,
            self.val.as_of,
            (
                TraceOperand(
                    "remaining cost basis",
                    h.holding.basis,
                    h.holding.currency[0],
                    h.holding.event_ids,
                ),
                TraceOperand("remaining units", h.holding.quantity, "shares", h.holding.event_ids),
            ),
        )

    def holding_formula(self) -> None:
        row = self.holdings.currentRow()
        if 0 <= row < len(self.held_ids):
            self.trace_dialog(self.holding_trace(self.held_ids[row]))

    def trade_formula(self) -> None:
        r = self.events.currentRow()
        if self.ledger and 0 <= r < len(self.event_rows):
            e = self.event_rows[r]
            trace = next(
                (
                    x
                    for x in self.ledger.traces
                    if e.kind in ("sell", "fx")
                    and e.id in x.input_ids
                    and x.as_of == e.effective
                    and x.metric in ("PF.REALIZED", "PF.FX")
                ),
                None,
            )
            if trace:
                self.trace_dialog(trace)
            else:
                self.message.setText(
                    "Select a posted sale or actual FX conversion for the calculation trace."
                )

    def show_trace(self, key: str) -> None:
        trace = self.traces.get(key)
        if trace:
            self.trace_dialog(trace)
        else:
            self.message.setText("This calculation is unavailable for the selected dates.")

    def trace_dialog(self, trace: CalculationTrace) -> None:
        self.value_selected.emit(
            ResearchValue(
                trace.metric,
                trace.value,
                trace.unit,
                trace.status,
                trace.substitution,
                trace.input_ids,
                " | ".join(trace.warnings),
                trace_operands=portfolio_trace(trace).nodes[:-1],
                trace_date=trace.as_of,
            )
        )
        inspect(self, portfolio_trace(trace), db_path=self.db_path)

    def render_chart(self, *_args: object) -> None:
        chart = QChart()
        chart.setTitle("No complete portfolio valuation")
        if (
            self.val is not None
            and self.chart_kind.currentData() == "allocation"
            and self.val.nav.value is not None
        ):
            categories = []
            values = []
            for h in self.val.holdings:
                if h.base_value is not None:
                    categories.append(
                        self.labels.get(h.holding.security_id, h.holding.security_id).split(" · ")[
                            0
                        ]
                    )
                    values.append(h.base_value)
            if self.val.cash_base is not None:
                categories.append("Cash")
                values.append(self.val.cash_base)
            if values:
                chart.setTitle("Allocation by holding · base currency")
                bars = QBarSet("Value")
                bars.setColor(QtGui.QColor("#B7657D" if self.theme == "dark" else "#781D35"))
                for v in values:
                    bars.append(float(v))
                series = QBarSeries()
                series.append(bars)
                chart.addSeries(series)
                x = QBarCategoryAxis()
                x.append(categories)
                chart.addAxis(x, QtCore.Qt.AlignmentFlag.AlignBottom)
                series.attachAxis(x)
                axis = _axis(
                    chart,
                    self.val.nav.unit,
                    0,
                    max(float(v) for v in values),
                    QtCore.Qt.AlignmentFlag.AlignLeft,
                )
                series.attachAxis(axis)
        elif self.chart_kind.currentData() == "nav" and self.history:
            complete = [(iso_day(d), v) for d, v in self.history if v is not None]
            if complete:
                chart.setTitle("Dated complete NAV observations · gaps omitted")
                origin = complete[0][0]
                series2 = QScatterSeries()
                series2.setColor(QtGui.QColor("#B7657D" if self.theme == "dark" else "#781D35"))
                coords = [((day - origin).days, float(v)) for day, v in complete if v is not None]
                for xval, y in coords:
                    series2.append(xval, y)
                chart.addSeries(series2)
                xax = _axis(
                    chart,
                    f"Days from {origin}",
                    min(x for x, _ in coords),
                    max(x for x, _ in coords),
                    QtCore.Qt.AlignmentFlag.AlignBottom,
                )
                yax = _axis(
                    chart,
                    self.p.base_currency if self.p else "",
                    min(y for _, y in coords),
                    max(y for _, y in coords),
                    QtCore.Qt.AlignmentFlag.AlignLeft,
                )
                series2.attachAxis(xax)
                series2.attachAxis(yax)
        _style_chart(chart, self.theme)
        self.chart.setChart(chart)

    def new_portfolio(self) -> None:
        data = _dialog_fields(
            self,
            "New portfolio — fixed weighted average",
            [
                ("name", ""),
                ("account", ""),
                ("base_currency", "XTS" if self.sample_mode else ""),
                ("base_regime", "demo-regime" if self.sample_mode else ""),
                ("fx_purpose", "portfolio"),
                ("max_age_days", "7"),
            ],
        )
        if not data:
            return
        try:
            with closing(self._conn()) as conn, transaction(conn):
                p = portfolio_repo.create_portfolio(
                    conn,
                    Portfolio(
                        "",
                        data["name"],
                        "demo" if self.sample_mode else "real",
                        data["account"],
                        data["base_currency"],
                        data["base_regime"],
                        fx_purpose=data["fx_purpose"],
                        max_age=int(data["max_age_days"]),
                    ),
                )
            self.load()
            self.select.setCurrentIndex(self.select.findData(p.id))
        except INVALID as exc:
            self._error(exc)

    def register(self) -> None:
        try:
            p = self._require()
            with closing(self._conn()) as conn:
                existing = {i.security_id for i in portfolio_repo.instruments(conn, p.id)}
                items = {
                    f"{i.legal_name_en} / {s.share_class} ({s.id})": s.id
                    for i in companies_repo.list_issuers(conn)
                    for s in companies_repo.list_securities(conn, i.id)
                    if s.id not in existing and s.archived_at is None
                }
                if not items:
                    raise ValueError("Create an unregistered company security first")
                choice, ok = W.QInputDialog.getItem(
                    self, "Select security", "Cash equity or ETF", list(items), editable=False
                )
                if not ok:
                    return
                sid = items[choice]
                defs = [
                    s
                    for s in market_repo.list_series(conn, security_id=sid)
                    if s.kind == "price" and s.basis == "unadjusted"
                ]
                prices = {"Auto only if unique": None, **{s.name: s.id for s in defs}}
                defaults = defs[0] if len(defs) == 1 else None
                data = _dialog_fields(
                    self,
                    "Register asset",
                    [
                        ("asset_type", "equity"),
                        ("currency", defaults.currency if defaults else p.base_currency),
                        ("regime", defaults.denomination if defaults else p.base_regime),
                        ("price_series", defaults.name if defaults else "Auto only if unique"),
                    ],
                    {"asset_type": ["equity", "etf"], "price_series": list(prices)},
                )
                if not data:
                    return
                with transaction(conn):
                    portfolio_repo.register_instrument(
                        conn,
                        Instrument(
                            p.id,
                            sid,
                            data["asset_type"],
                            data["currency"],
                            data["regime"],
                            prices[data["price_series"]],
                        ),
                    )
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def new_event(self) -> None:
        try:
            p = self._require()
            kind, ok = W.QInputDialog.getItem(
                self,
                "Transaction type",
                "Choose supported event or record unsupported issue",
                [k for k in KINDS if k != "reverse"] + ["unsupported"],
                editable=False,
            )
            if not ok:
                return
            with closing(self._conn()) as conn:
                instruments = portfolio_repo.instruments(conn, p.id)
                rows = portfolio_repo.events(conn, p.id)
                day = self.end.text()
                seq = max((e.sequence for e in rows if e.effective == day), default=0) + 1
                sid = None
                currency = p.base_currency
                regime = p.base_regime
                if kind in ("buy", "sell", "dividend", "split"):
                    choices = {
                        self.labels.get(i.security_id, i.security_id): i for i in instruments
                    }
                    if not choices:
                        raise ValueError("Register an asset first")
                    label, ok = W.QInputDialog.getItem(
                        self, "Security", "Asset", list(choices), editable=False
                    )
                    if not ok:
                        return
                    i = choices[label]
                    sid = i.security_id
                    currency = i.currency
                    regime = i.regime
                fields = [
                    ("stable_id", uuid4().hex),
                    ("effective", day),
                    ("sequence", str(seq)),
                    ("currency", currency),
                    ("regime", regime),
                ]
                if kind in ("buy", "sell", "split"):
                    fields += [("quantity", ""), ("price", "")]
                elif kind != "unsupported":
                    fields += [("amount", "")]
                if kind in ("buy", "sell", "fx"):
                    fields += [("fee", "0")]
                if kind == "fx":
                    fields += [
                        ("target_currency", ""),
                        ("target_regime", ""),
                        ("target_amount", ""),
                    ]
                if kind == "unsupported":
                    fields += [("unsupported_type", "CFD / unsupported transaction")]
                fields += [
                    ("state", "Unsupported" if kind == "unsupported" else "Review"),
                    ("source", ""),
                    ("note", ""),
                ]
                data = _dialog_fields(
                    self,
                    "New "
                    + kind
                    + (" (quantity/price = new/old ratio)" if kind == "split" else ""),
                    fields,
                    {"state": ["Unsupported"] if kind == "unsupported" else ["Review", "Verified"]},
                )
                if data is None:
                    return
                item = Event(
                    data["stable_id"],
                    p.id,
                    data["effective"],
                    int(data["sequence"]),
                    data.get("unsupported_type", kind),
                    data["currency"],
                    data["regime"],
                    sid,
                    data.get("quantity") or None,
                    data.get("price") or None,
                    data.get("amount") or None,
                    data.get("fee", "0"),
                    data.get("target_currency", ""),
                    data.get("target_regime", ""),
                    data.get("target_amount") or None,
                    data["source"],
                    data["note"],
                    data["state"],
                )
                self.confirm_post(conn, p, item)
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def confirm_post(self, conn: sqlite3.Connection, p: Portfolio, item: Event) -> None:
        item, new = portfolio_repo.preview_event(conn, item, today=date.today().isoformat())
        if not new:
            self.message.setText("Identical event already posted; no duplicate.")
            return
        staged = replay(
            p,
            portfolio_repo.instruments(conn, p.id),
            portfolio_repo.events(conn, p.id) + [item],
            as_of=date.today().isoformat(),
        )
        desc = (
            f"{item.kind} · {item.state}\nDate/sequence: {item.effective}/{item.sequence}\nSource: {item.source}\nResulting cash: "
            + ", ".join(f"{k[0]} {v}" for k, v in staged.cash.items())
            + "\nHoldings: "
            + ", ".join(f"{self.labels.get(k, k)} {h.quantity}" for k, h in staged.holdings.items())
        )
        if (
            W.QMessageBox.question(self, "Confirm immutable event", desc[:1200])
            == W.QMessageBox.StandardButton.Yes
        ):
            with transaction(conn):
                portfolio_repo.post_event(conn, item, today=date.today().isoformat())

    def reverse(self) -> None:
        try:
            p = self._require()
            row = self.events.currentRow()
            if not 0 <= row < len(self.event_rows):
                raise ValueError("Select a ledger event")
            prior = self.event_rows[row]
            with closing(self._conn()) as conn:
                day = self.end.text()
                seq = (
                    max(
                        (
                            e.sequence
                            for e in portfolio_repo.events(conn, p.id)
                            if e.effective == day
                        ),
                        default=0,
                    )
                    + 1
                )
                data = _dialog_fields(
                    self,
                    "Reverse event (original retained)",
                    [("effective", day), ("sequence", str(seq)), ("source", ""), ("reason", "")],
                )
                if data:
                    self.confirm_post(
                        conn,
                        p,
                        Event(
                            uuid4().hex,
                            p.id,
                            data["effective"],
                            int(data["sequence"]),
                            "reverse",
                            source=data["source"],
                            note=data["reason"],
                            reversal_of=prior.id,
                        ),
                    )
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def import_csv(self) -> None:
        try:
            p = self._require()
            path, _ = W.QFileDialog.getOpenFileName(
                self, "Import stable event CSV", "", "CSV (*.csv)"
            )
            if not path:
                return
            stage = svc.stage_csv(Path(path), p)
            if stage.errors or not stage.events:
                raise ValueError("; ".join(stage.errors) or "Empty CSV")
            with closing(self._conn()) as conn:
                # Replay a staged batch in a rolled-back transaction before confirmation.
                conn.execute("BEGIN")
                try:
                    for e in stage.events:
                        portfolio_repo.post_event(conn, e, today=date.today().isoformat())
                finally:
                    conn.execute("ROLLBACK")
                prompt = "\n".join(
                    f"{e.id} · {e.effective} · {e.kind} · {e.state}" for e in stage.events[:12]
                )
                if (
                    W.QMessageBox.question(
                        self,
                        "Confirm validated import",
                        f"{len(stage.events)} events; first 12:\n{prompt}",
                    )
                    != W.QMessageBox.StandardButton.Yes
                ):
                    return
                svc.commit_batch(conn, stage, today=date.today().isoformat())
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def export_csv(self) -> None:
        try:
            p = self._require()
            path, _ = W.QFileDialog.getSaveFileName(
                self, "Export ledger / import template", "portfolio-events.csv", "CSV (*.csv)"
            )
            if path:
                with closing(self._conn()) as conn:
                    svc.export_events(Path(path), portfolio_repo.events(conn, p.id))
                self.message.setText("Exported stable ledger event rows (CSV).")
        except INVALID as exc:
            self._error(exc)

    def flow_boundary(self) -> None:
        try:
            p = self._require()
            r = self.events.currentRow()
            if not 0 <= r < len(self.event_rows):
                raise ValueError("Select an external cash event")
            e = self.event_rows[r]
            if e.kind not in EXTERNAL or e.state != "Verified":
                raise ValueError("Select verified external flow")
            data = _dialog_fields(
                self,
                "Verified source: pre / post external flow NAV",
                [("before_nav", ""), ("after_nav", ""), ("source", "")],
            )
            if not data:
                return
            with closing(self._conn()) as conn, transaction(conn):
                assert e.amount_text is not None
                amt = decimal_value(e.amount_text) * (
                    -1 if e.kind in ("withdrawal", "transfer_out") else 1
                )
                translated = svc.translate(conn, p, amt, e.key, e.effective)
                if (
                    translated.amount is None
                    or decimal_value(data["after_nav"])
                    != decimal_value(data["before_nav"]) + translated.amount
                ):
                    raise ValueError(
                        "After NAV must equal before NAV plus exact translated external cash flow"
                    )
                portfolio_repo.add_boundary(
                    conn,
                    portfolio_repo.BoundaryRecord(
                        "", p.id, e.id, data["before_nav"], data["after_nav"], data["source"]
                    ),
                )
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def new_reconciliation(self) -> None:
        try:
            p = self._require()
            data = _dialog_fields(
                self,
                "Statement reconciliation",
                [
                    ("effective", self.end.text()),
                    ("kind", "cash"),
                    ("key", p.base_currency),
                    ("regime", p.base_regime),
                    ("expected", ""),
                    ("source", ""),
                ],
                {"kind": ["cash", "holding"]},
            )
            if not data:
                return
            with closing(self._conn()) as conn, transaction(conn):
                portfolio_repo.add_reconciliation(
                    conn,
                    portfolio_repo.Reconciliation(
                        "",
                        p.id,
                        data["effective"],
                        data["kind"],
                        data["key"],
                        data["regime"],
                        data["expected"],
                        data["source"],
                    ),
                    today=date.today().isoformat(),
                )
            self.refresh()
        except INVALID as exc:
            self._error(exc)

    def freeze(self) -> None:
        try:
            p = self._require()
            if (
                W.QMessageBox.question(
                    self,
                    "Freeze report",
                    "Save immutable calculation inputs, statuses and results?",
                )
                == W.QMessageBox.StandardButton.Yes
            ):
                with closing(self._conn()) as conn, transaction(conn):
                    svc.freeze_report(
                        conn,
                        p,
                        self.start.text(),
                        self.end.text(),
                        str(self.benchmark.currentData() or ""),
                    )
                self.refresh()
                self.message.setText("Frozen snapshot saved.")
        except INVALID as exc:
            self._error(exc)

    def inspect_saved_traces(self) -> None:
        row = self.reports.currentRow()
        if not 0 <= row < len(self.snapshot_rows):
            self.message.setText("Select a frozen snapshot.")
            return
        s = self.snapshot_rows[row]
        if sha256(s.body_json.encode()).hexdigest() != s.sha256:
            self.message.setText("Snapshot integrity mismatch.")
            return
        conn = self._conn()
        try:
            inspect_snapshot(
                self, conn, "portfolio", s.id, json.loads(s.body_json).get("formula_trace_digests")
            )
        finally:
            conn.close()

    def export_snapshot(self) -> None:
        try:
            row = self.reports.currentRow()
            if not 0 <= row < len(self.snapshot_rows):
                raise ValueError("Select a frozen snapshot")
            s = self.snapshot_rows[row]
            path, _ = W.QFileDialog.getSaveFileName(
                self, "Export PDF, CSV and exact JSON", "portfolio-report.pdf", "PDF (*.pdf)"
            )
            if path:
                dest = Path(path).with_suffix(".pdf")
                write_portfolio_pdf(dest, s)
                svc.write_snapshot_json(dest.with_suffix(".json"), s)
                svc.write_snapshot_csv(dest.with_suffix(".csv"), s)
                self.message.setText("Exported all three files from the same frozen snapshot.")
        except INVALID as exc:
            self._error(exc)
