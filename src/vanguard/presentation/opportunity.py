"""Offline equal-capital scenario editor with frozen results and exact formula inspection."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from PySide6 import QtCharts as C
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter

from vanguard.application import opportunity as svc
from vanguard.application.demo_opportunity import demo_comparison
from vanguard.domain.engine.opportunity import (
    ACCESS,
    ASSETS,
    FX,
    SCENARIOS,
    Asset,
    CashFlow,
    Comparison,
    Input,
    Scenario,
    canonical,
    comparison_from_json,
    numeric,
)
from vanguard.domain.engine.trace import deserialize_trace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.opportunity_report import display, export
from vanguard.infrastructure.repositories import opportunity_repo as repo
from vanguard.presentation.formula_inspector import (
    TRACE_ROLE,
    bind_cell,
    enable_table_inspector,
    inspect,
)


def line(value: object = "", placeholder: str = "") -> W.QLineEdit:
    widget = W.QLineEdit(str(value) if value is not None else "")
    widget.setPlaceholderText(placeholder)
    return widget


def combo(options: tuple[str, ...], current: str = "") -> W.QComboBox:
    widget = W.QComboBox()
    widget.addItems(options)
    if current:
        widget.setCurrentText(current)
    return widget


def button(label: str, action: Any) -> W.QPushButton:
    b = W.QPushButton(label)
    b.clicked.connect(action)
    return b


def table(headers: tuple[str, ...]) -> W.QTableWidget:
    w = W.QTableWidget(0, len(headers))
    w.setHorizontalHeaderLabels(headers)
    w.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
    w.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
    w.setAlternatingRowColors(True)
    w.verticalHeader().hide()
    w.horizontalHeader().setStretchLastSection(True)
    return w


def put(w: W.QTableWidget, row: int, column: int, value: object) -> W.QTableWidgetItem:
    item = W.QTableWidgetItem(str(value))
    item.setToolTip(str(value))
    w.setItem(row, column, item)
    return item


def scroll_form() -> tuple[W.QScrollArea, W.QFormLayout]:
    area = W.QScrollArea()
    area.setWidgetResizable(True)
    content = W.QWidget()
    form = W.QFormLayout(content)
    form.setFieldGrowthPolicy(W.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setRowWrapPolicy(W.QFormLayout.RowWrapPolicy.WrapLongRows)
    area.setWidget(content)
    return area, form


class Quote(W.QWidget):
    """Each number maintains its own explicit rationale, as-of, and observation identifier."""

    def __init__(self, value: Input | None, as_of: str, picker: Any = None) -> None:
        super().__init__()
        self.original = value
        self.amount = line(value.value if value else None, "Missing ≠ zero")
        self.source = line(value.source if value else "", "Source / rationale")
        self.as_of = line(value.as_of if value and value.as_of else as_of, "YYYY-MM-DD")
        self.kind = combo(("Assumption", "Observed"), value.kind if value else "")
        self.link = W.QLabel(
            value.observation_id[:12] if value and value.observation_id else "Manual"
        )
        layout = W.QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.amount, 0, 0)
        layout.addWidget(self.kind, 0, 1)
        layout.addWidget(self.as_of, 0, 2)
        layout.addWidget(self.source, 1, 0, 1, 3)
        if picker is not None:
            layout.addWidget(button("Local evidence…", lambda: self.pick(picker)), 2, 0, 1, 2)
            layout.addWidget(self.link, 2, 2)
        for field in (self.amount, self.source, self.as_of):
            field.textEdited.connect(lambda: self.link.setText("Edited / manual"))
        self.kind.currentTextChanged.connect(lambda: self.link.setText("Edited / manual"))

    def pick(self, picker: Any) -> None:
        try:
            choices = picker()
            if not choices:
                W.QMessageBox.information(
                    self, "Local evidence", "No matching verified observations."
                )
                return
            selected, ok = W.QInputDialog.getItem(
                self, "Local evidence", "Select exact record", [x[0] for x in choices], 0, False
            )
            if ok:
                self.original = next(x[1] for x in choices if x[0] == selected)
                assert self.original is not None
                self.amount.setText(str(self.original.value))
                self.source.setText(self.original.source)
                self.as_of.setText(self.original.as_of)
                self.kind.setCurrentText(self.original.kind)
                self.link.setText(self.original.observation_id[:12])
        except (ValueError, RuntimeError, sqlite3.Error, OSError, ArithmeticError, KeyError) as exc:
            W.QMessageBox.warning(self, "Evidence unavailable", str(exc))

    def value(self) -> Input:
        value = numeric(self.amount.text()) if self.amount.text().strip() else None
        new = Input(
            value, self.source.text().strip(), self.as_of.text().strip(), self.kind.currentText()
        )
        if self.original and new == replace(self.original, observation_id=""):
            return self.original
        return new

    def optional(self) -> Input | None:
        return self.value() if self.amount.text().strip() else None


class FlowDialog(W.QDialog):
    def __init__(
        self,
        c: Comparison,
        currency: str,
        regime: str,
        existing: CashFlow | None,
        parent: W.QWidget,
    ):
        super().__init__(parent)
        self.setWindowTitle("Dated income or cost")
        self.resize(690, 360)
        self.c, self.currency, self.regime = c, currency, regime
        form = W.QFormLayout(self)
        self.when = line(existing.date if existing else c.end)
        self.kind = combo(("Income", "Cost"), existing.kind if existing else "")
        self.label = line(existing.label if existing else "", "Dividend, coupon, storage fee…")
        self.basis = combo(("Per unit", "Fixed"), existing.basis if existing else "")
        self.amount = Quote(existing.amount if existing else None, c.as_of)
        self.fx = Quote(existing.fx.rate if existing and existing.fx else None, c.as_of)
        for name, field in (
            ("Cash-flow date", self.when),
            ("Kind", self.kind),
            ("Label", self.label),
            ("Amount basis", self.basis),
            ("Positive magnitude", self.amount),
            ("FX local / base (blank for identity)", self.fx),
        ):
            form.addRow(name, field)
        self.fx_original = existing.fx if existing else None
        self.result_flow: CashFlow | None = None
        buttons = W.QDialogButtonBox(
            W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.finish)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def finish(self) -> None:
        try:
            d = self.when.text().strip()
            rate = self.fx.optional()
            fx = (
                FX(rate, self.currency, self.regime, self.c.base_currency, self.c.base_regime, d)
                if rate
                else None
            )
            if self.fx_original and rate == self.fx_original.rate:
                fx = self.fx_original
            self.result_flow = CashFlow(
                d,
                self.kind.currentText(),
                self.label.text(),
                self.amount.value(),
                self.basis.currentText(),
                fx,
            )
            self.accept()
        except ValueError as exc:
            W.QMessageBox.warning(self, "Invalid cash flow", str(exc))


class AssetDialog(W.QDialog):
    def __init__(
        self,
        c: Comparison,
        db_path: Path,
        existing: Asset | None,
        parent: W.QWidget,
        issuer_id: str = "",
    ):
        super().__init__(parent)
        self.c, self.db_path, self.original = c, db_path, existing
        self.result_asset: Asset | None = None
        self.setWindowTitle("Edit instrument" if existing else "Add instrument")
        self.resize(870, 700)
        layout = W.QVBoxLayout(self)
        tabs = W.QTabWidget()
        layout.addWidget(tabs)
        area, form = scroll_form()
        tabs.addTab(area, "Instrument")
        self.name = line(existing.name if existing else "")
        self.kind = combo(ASSETS, existing.kind if existing else "")
        self.currency = line(existing.currency if existing else c.base_currency)
        self.regime = line(existing.regime if existing else c.base_regime)
        self.unit = line(
            existing.unit if existing else "share",
            "share / gram / troy ounce / bill / currency unit",
        )
        self.step = line(existing.quantity_step if existing else "1")
        self.access = combo(ACCESS, existing.access if existing else "Unknown")
        self.access_note = line(
            existing.access_note if existing else "", "Where/how available, or why unknown"
        )
        self.risks = line(
            existing.risks if existing else "", "Liquidity, volatility, custody, credit…"
        )
        self.valuation = W.QComboBox()
        self.valuation.addItem("Manual instrument — no linked model", ("", ""))
        with closing(connect(db_path, create=False)) as conn:
            choices = svc.equity_choices(conn)
        if issuer_id:
            with closing(connect(db_path, create=False)) as conn:
                preferred = svc.equity_choices(conn, issuer_id)
            choices = preferred + [x for x in choices if x not in preferred]
        if (
            existing
            and existing.valuation_ref
            and not any(
                x[2] == existing.valuation_ref and x[1] == existing.security_id for x in choices
            )
        ):
            choices.insert(
                0,
                (
                    "Previously selected model (unavailable now)",
                    existing.security_id,
                    existing.valuation_ref,
                ),
            )
        for label, sec, ref in choices:
            self.valuation.addItem(label, (sec, ref))
        if existing:
            index = self.valuation.findData((existing.security_id, existing.valuation_ref))
            if index >= 0:
                self.valuation.setCurrentIndex(index)
        self.entry = Quote(existing.entry_price if existing else None, c.as_of, self.pick_price)
        self.fee = Quote(existing.entry_fee if existing else None, c.as_of)
        self.premium = Quote(existing.entry_premium if existing else None, c.as_of)
        self.entry_fx = Quote(
            existing.entry_fx.rate if existing and existing.entry_fx else None,
            c.as_of,
            lambda: self.pick("fx"),
        )
        self.purity = line(existing.purity if existing else None, "e.g. 0.999; metals only")
        self.face = Quote(existing.face if existing else None, c.as_of)
        self.maturity = line(existing.maturity if existing else "", "YYYY-MM-DD")
        self.coupon = line(
            existing.coupon_note if existing else "",
            "Dirty price / accrued interest; no coupon for bill",
        )
        self.dates = line(
            ", ".join(existing.coupon_dates) if existing else "", "Comma-separated coupon dates"
        )
        self.confirm = W.QCheckBox("Complete coupon schedule / explicit no coupons")
        self.confirm.setChecked(existing.schedule_confirmed if existing else False)
        self.yield_quote = Quote(existing.benchmark_yield if existing else None, c.as_of)
        for name, field in (
            ("Instrument name", self.name),
            ("Asset class", self.kind),
            ("Currency", self.currency),
            ("Currency regime", self.regime),
            ("Price/quantity unit", self.unit),
            ("Quantity increment", self.step),
            ("Access", self.access),
            ("Access evidence / constraint", self.access_note),
            ("Material risks", self.risks),
            ("Equity valuation revision", self.valuation),
            ("Entry price per unit", self.entry),
            ("Fixed entry fee", self.fee),
            ("Entry premium per unit (metals; otherwise 0)", self.premium),
            ("Entry FX local / base", self.entry_fx),
            ("Physical purity fraction", self.purity),
            ("Fixed income face per unit", self.face),
            ("Treasury maturity", self.maturity),
            ("Coupon / price basis", self.coupon),
            ("Expected coupon dates in horizon", self.dates),
            ("Schedule confirmation", self.confirm),
            ("Quoted yield fraction (context only)", self.yield_quote),
        ):
            form.addRow(name, field)
        self.scenarios: list[
            tuple[str, Quote, Quote, Quote, Quote, Quote, list[CashFlow], W.QTableWidget]
        ] = []
        for i, name in enumerate(SCENARIOS):
            s = existing.scenarios[i] if existing else None
            area, sf = scroll_form()
            tabs.addTab(area, name)
            price = Quote(s.exit_price if s else None, c.as_of)
            fee = Quote(s.exit_fee if s else None, c.as_of)
            tax = Quote(s.tax if s else None, c.as_of)
            fx = Quote(s.exit_fx.rate if s and s.exit_fx else None, c.as_of)
            interest = Quote(s.term_interest if s else None, c.as_of)
            for label, field in (
                ("Assumed terminal price per unit", price),
                ("Fixed exit / withdrawal fee", fee),
                ("Fixed terminal tax", tax),
                ("Terminal FX local / base", fx),
                ("Total term interest fraction (cash/deposit)", interest),
            ):
                sf.addRow(label, field)
            flows = list(s.cashflows) if s else []
            ft = table(("Date", "Kind", "Label", "Amount", "Basis", "FX"))
            ft.setMinimumHeight(155)
            self.scenarios.append((name, price, fee, tax, fx, interest, flows, ft))
            controls = W.QHBoxLayout()
            controls.addWidget(
                button("Add flow", lambda _=False, idx=i: self.edit_flow(idx, False))
            )
            controls.addWidget(
                button("Edit flow", lambda _=False, idx=i: self.edit_flow(idx, True))
            )
            controls.addWidget(button("Remove flow", lambda _=False, idx=i: self.remove_flow(idx)))
            sf.addRow("Dated flows", controls)
            sf.addRow(ft)
            self.fill_flows(i)
        self.notice = W.QLabel(
            "Blank inputs remain missing. Enter explicit zero with rationale for fees/tax. FX is local units per one base unit; future values are assumptions."
        )
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        buttons = W.QDialogButtonBox(
            W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.finish)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def pick(self, kind: str, security: str = "") -> list[tuple[str, Input]]:
        with closing(connect(self.db_path, create=False)) as conn:
            return svc.observation_choices(conn, self.c.as_of, kind=kind, security_id=security)

    def pick_price(self) -> list[tuple[str, Input]]:
        sec, _ref = self.valuation.currentData()
        kind = self.kind.currentText()
        return self.pick("commodity" if kind in ("Gold", "Silver") else "price", sec)

    def fill_flows(self, i: int) -> None:
        *_fields, flows, ft = self.scenarios[i]
        ft.setRowCount(len(flows))
        for r, f in enumerate(flows):
            for col, value in enumerate(
                (
                    f.date,
                    f.kind,
                    f.label,
                    f.amount.value,
                    f.basis,
                    f.fx.rate.value if f.fx else "Identity / missing",
                )
            ):
                put(ft, r, col, value)

    def edit_flow(self, i: int, edit: bool) -> None:
        *_fields, flows, ft = self.scenarios[i]
        r = ft.currentRow()
        if edit and r < 0:
            return
        dialog = FlowDialog(
            self.c,
            self.currency.text().strip().upper(),
            self.regime.text().strip(),
            flows[r] if edit else None,
            self,
        )
        if dialog.exec() and dialog.result_flow:
            if edit:
                flows[r] = dialog.result_flow
            else:
                flows.append(dialog.result_flow)
            self.fill_flows(i)

    def remove_flow(self, i: int) -> None:
        *_fields, flows, ft = self.scenarios[i]
        if ft.currentRow() >= 0:
            del flows[ft.currentRow()]
            self.fill_flows(i)

    def finish(self) -> None:
        try:
            curr, regime = self.currency.text().strip().upper(), self.regime.text().strip()

            def fx_value(q: Quote, when: str, old: FX | None) -> FX | None:
                rate = q.optional()
                if old and rate == old.rate:
                    return old
                return (
                    FX(rate, curr, regime, self.c.base_currency, self.c.base_regime, when)
                    if rate
                    else None
                )

            sec, ref = self.valuation.currentData()
            scenarios = tuple(
                Scenario(
                    n,
                    p.value(),
                    f.value(),
                    t.value(),
                    fx_value(
                        fx,
                        self.c.end,
                        self.original.scenarios[i].exit_fx if self.original else None,
                    ),
                    tuple(flows),
                    interest.optional(),
                )
                for i, (n, p, f, t, fx, interest, flows, _ft) in enumerate(self.scenarios)
            )
            self.result_asset = Asset(
                self.original.id if self.original else uuid4().hex,
                self.name.text().strip(),
                self.kind.currentText(),
                curr,
                regime,
                self.unit.text().strip(),
                numeric(self.step.text()),
                self.access.currentText(),
                self.access_note.text(),
                self.risks.text(),
                self.entry.value(),
                self.fee.value(),
                self.premium.value(),
                fx_value(
                    self.entry_fx, self.c.start, self.original.entry_fx if self.original else None
                ),
                scenarios,
                numeric(self.purity.text()) if self.purity.text().strip() else None,
                self.face.optional(),
                self.maturity.text().strip(),
                self.coupon.text(),
                self.confirm.isChecked(),
                sec,
                ref,
                self.yield_quote.optional(),
                tuple(d.strip() for d in self.dates.text().split(",") if d.strip()),
            )
            self.accept()
        except ValueError as exc:
            W.QMessageBox.warning(self, "Invalid instrument", str(exc))


def records(evaluation: Any) -> dict[str, Any]:
    def record(row: Any) -> dict[str, Any]:
        r = asdict(row)
        r["traces"] = [json.loads(t.canonical_json()) for t in row.traces]
        return dict(json.loads(canonical(r)))

    return {
        "rows": [record(r) for r in evaluation.rows],
        "relative": [record(r) for r in evaluation.relative],
    }


class OpportunityPage(W.QWidget):
    trace_selected = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.db_path: Path | None = None
        self.sample_mode = False
        self.issuer_id = ""
        self.assets: list[Asset] = []
        self.snapshot: repo.Snapshot | None = None
        self.revision_of: str | None = None
        self.theme = "light"
        self.last_data: dict[str, Any] = {"rows": [], "relative": []}
        layout = W.QVBoxLayout(self)
        title = W.QLabel("Investment Opportunity Desk")
        title.setObjectName("plannedTitle")
        layout.addWidget(title)
        self.notice = W.QLabel(
            "Offline forward scenarios · equal capital · no automatic investment recommendation"
        )
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        toolbar = W.QHBoxLayout()
        self.new_btn = button("New", self.new)
        self.sample_btn = button("Synthetic example", self.synthetic)
        self.history = W.QComboBox()
        self.history.setMinimumWidth(140)
        self.load_btn = button("Open frozen", self.open_selected)
        self.revise_btn = button("Edit as revision", self.edit_revision)
        self.freeze_btn = button("Freeze", self.freeze_dialog)
        self.export_btn = button("Export PDF / CSV / JSON", self.export_dialog)
        for w in (self.new_btn, self.sample_btn, self.freeze_btn, self.export_btn):
            toolbar.addWidget(w)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        archive = W.QHBoxLayout()
        archive.addWidget(W.QLabel("Frozen history"))
        archive.addWidget(self.history, 1)
        archive.addWidget(self.load_btn)
        archive.addWidget(self.revise_btn)
        layout.addLayout(archive)
        self.tabs = W.QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.editor, form = scroll_form()
        self.tabs.addTab(self.editor, "Inputs")
        self.title = line()
        self.asof = line()
        self.start = line()
        self.end = line()
        self.base = line()
        self.regime = line()
        self.budget = line()
        self.view = W.QPlainTextEdit()
        self.view.setMaximumHeight(76)
        self.inflation = [Quote(None, date.today().isoformat()) for _ in SCENARIOS]
        for label, field in (
            ("Comparison title", self.title),
            ("Analysis as of (YYYY-MM-DD)", self.asof),
            ("Investment start", self.start),
            ("Exact horizon end", self.end),
            ("Base currency", self.base),
            ("Denomination / regime", self.regime),
            ("Equal starting budget", self.budget),
            ("Owner assessment (never generated)", self.view),
        ):
            form.addRow(label, field)
        self.asset_table = table(("Name", "Class", "Currency", "Access", "Entry price", "Model"))
        self.asset_table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.asset_table.setMinimumHeight(180)
        tools = W.QHBoxLayout()
        tools.addWidget(button("Add instrument", lambda: self.edit_asset(False)))
        tools.addWidget(button("Edit", lambda: self.edit_asset(True)))
        tools.addWidget(button("Remove", self.remove_asset))
        form.addRow("Comparison instruments", tools)
        form.addRow(self.asset_table)
        self.stock = W.QComboBox()
        self.benchmark = W.QComboBox()
        form.addRow("Equity for relative comparison", self.stock)
        form.addRow("Alternative for relative comparison", self.benchmark)
        for name, inflation_field in zip(SCENARIOS, self.inflation, strict=True):
            form.addRow(f"{name} cumulative base inflation fraction (optional)", inflation_field)
        form.addRow(button("Calculate scenarios", self.calculate))
        results = W.QWidget()
        rl = W.QVBoxLayout(results)
        rl.addWidget(
            W.QLabel(
                "Net base HPR includes residual cash, dated FX, costs and taxes. Annualized ACT/365. Select a metric to inspect exact values."
            )
        )
        self.result_table = table(
            (
                "Instrument",
                "Scenario",
                "Availability",
                "Status",
                "Quantity",
                "Residual",
                "End wealth",
                "Net HPR",
                "Local HPR",
                "Annualized",
                "Real HPR",
                "Warnings",
            )
        )
        rl.addWidget(self.result_table)
        enable_table_inspector(self.result_table, lambda: self.db_path)
        self.tabs.addTab(results, "Results")
        relative = W.QWidget()
        rlayout = W.QVBoxLayout(relative)
        rlayout.addWidget(
            W.QLabel(
                "Spread (percentage points) and fixed-cost break-even stock sale price; only verified available, complete scenarios."
            )
        )
        self.relative_table = table(
            ("Scenario", "Equity", "Alternative", "Spread pp", "Break-even exit", "Warning")
        )
        rlayout.addWidget(self.relative_table)
        enable_table_inspector(self.relative_table, lambda: self.db_path)
        self.tabs.addTab(relative, "Relative")
        charts = W.QWidget()
        cl = W.QVBoxLayout(charts)
        cl.addWidget(
            W.QLabel(
                "Complete verified-available scenarios only · net base holding-period return (%) · select a bar to inspect"
            )
        )
        self.chart = C.QChartView()
        self.chart.setRenderHint(QPainter.RenderHint.Antialiasing)
        cl.addWidget(self.chart, 1)
        self.tabs.addTab(charts, "Chart")
        self.details = W.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.tabs.addTab(self.details, "Evidence")
        for tab in (results, relative, charts):
            for caption in tab.findChildren(W.QLabel):
                caption.setWordWrap(True)
        for t in (self.result_table, self.relative_table):
            t.currentItemChanged.connect(self.emit_trace)
        self.new()
        for field in (
            self.title,
            self.asof,
            self.start,
            self.end,
            self.base,
            self.regime,
            self.budget,
        ):
            field.textEdited.connect(self.invalidate)
        for quote in self.inflation:
            for field in (quote.amount, quote.source, quote.as_of):
                field.textEdited.connect(self.invalidate)
            quote.kind.activated.connect(self.invalidate)
        self.stock.activated.connect(self.invalidate)
        self.benchmark.activated.connect(self.invalidate)
        self.view.textChanged.connect(self.invalidate_if_draft)

    def emit_trace(
        self, current: W.QTableWidgetItem | None, _previous: W.QTableWidgetItem | None
    ) -> None:
        self.trace_selected.emit(current.data(TRACE_ROLE) if current else None)

    def invalidate_if_draft(self) -> None:
        if self.snapshot is None:
            self.invalidate()

    def set_workspace(self, db_path: Path, sample_mode: bool) -> None:
        if self.db_path != db_path:
            self.db_path, self.sample_mode = db_path, sample_mode
            self.issuer_id = ""
            self.new()
        self.refresh_history()

    def set_theme(self, name: str) -> None:
        self.theme = name
        self.render_chart()

    def refresh_history(self) -> None:
        if self.db_path is None:
            return
        with closing(connect(self.db_path, create=False)) as conn:
            rows = repo.list_snapshots(conn)
        old = self.history.currentData()
        self.history.clear()
        for sid, title, rev, _created in rows:
            self.history.addItem(f"{title} · v{rev}", sid)
        index = self.history.findData(old)
        if index >= 0:
            self.history.setCurrentIndex(index)
        self.load_btn.setEnabled(bool(rows))

    def new(self) -> None:
        today = date.today()
        self.snapshot = None
        self.revision_of = None
        self.fill(
            Comparison(
                "New comparison",
                today.isoformat(),
                today.isoformat(),
                (today + timedelta(days=365)).isoformat(),
                "USD",
                "native",
                numeric("1000"),
                (),
            )
        )
        self.last_data = {"rows": [], "relative": []}
        self.details.clear()
        self.render_results(self.last_data)
        self.state()
        self.tabs.setCurrentIndex(0)
        self.notice.setText(
            "Draft · enter dated evidence and explicit assumptions. No quotes are fetched."
        )

    def synthetic(self) -> None:
        if not self.sample_mode:
            return
        self.snapshot = None
        self.revision_of = None
        self.fill(demo_comparison())
        self.state()
        self.calculate()

    def fill(self, c: Comparison) -> None:
        for field, value in (
            (self.title, c.title),
            (self.asof, c.as_of),
            (self.start, c.start),
            (self.end, c.end),
            (self.base, c.base_currency),
            (self.regime, c.base_regime),
            (self.budget, c.budget),
        ):
            field.setText(str(value))
        self.view.setPlainText(c.owner_view)
        self.assets = list(c.assets)
        for w, v in zip(self.inflation, c.inflation, strict=True):
            w.original = v
            w.amount.setText(str(v.value) if v and v.value is not None else "")
            w.source.setText(v.source if v else "")
            w.as_of.setText(v.as_of if v else c.as_of)
            w.kind.setCurrentText(v.kind if v else "Assumption")
        self.fill_assets(c.equity_asset_id, c.benchmark_asset_id)

    def fill_assets(self, stock: str = "", alternate: str = "") -> None:
        stock = stock or self.stock.currentData() or ""
        alternate = alternate or self.benchmark.currentData() or ""
        self.stock.clear()
        self.benchmark.clear()
        for w in (self.stock, self.benchmark):
            w.addItem("None", "")
        self.asset_table.setRowCount(len(self.assets))
        for r, a in enumerate(self.assets):
            for col, value in enumerate(
                (
                    a.name,
                    a.kind,
                    a.currency,
                    a.access,
                    a.entry_price.value,
                    a.valuation_ref or "Manual",
                )
            ):
                put(self.asset_table, r, col, value)
            if a.kind == "Equity":
                self.stock.addItem(a.name, a.id)
            self.benchmark.addItem(a.name, a.id)
        self.stock.setCurrentIndex(max(0, self.stock.findData(stock)))
        self.benchmark.setCurrentIndex(max(0, self.benchmark.findData(alternate)))

    def comparison(self) -> Comparison:
        return Comparison(
            self.title.text().strip(),
            self.asof.text().strip(),
            self.start.text().strip(),
            self.end.text().strip(),
            self.base.text().strip().upper(),
            self.regime.text().strip(),
            numeric(self.budget.text()),
            tuple(self.assets),
            tuple(w.optional() for w in self.inflation),
            self.benchmark.currentData() or "",
            self.stock.currentData() or "",
            self.view.toPlainText().strip(),
        )

    def edit_asset(self, existing: bool) -> None:
        if not self.db_path:
            return
        row = self.asset_table.currentRow()
        if existing and row < 0:
            return
        try:
            d = AssetDialog(
                self.comparison(),
                self.db_path,
                self.assets[row] if existing else None,
                self,
                self.issuer_id,
            )
            if d.exec() and d.result_asset:
                if existing:
                    self.assets[row] = d.result_asset
                else:
                    self.assets.append(d.result_asset)
                self.fill_assets()
                self.invalidate()
        except (ValueError, RuntimeError, sqlite3.Error, OSError, ArithmeticError, KeyError) as exc:
            W.QMessageBox.warning(self, "Cannot open instrument", str(exc))

    def remove_asset(self) -> None:
        if self.asset_table.currentRow() >= 0:
            del self.assets[self.asset_table.currentRow()]
            self.fill_assets()
            self.invalidate()

    def invalidate(self) -> None:
        self.last_data = {"rows": [], "relative": []}
        self.render_results(self.last_data)
        self.details.clear()
        self.trace_selected.emit(None)
        self.notice.setText("Draft changed · calculate again before review.")

    def state(self) -> None:
        frozen = self.snapshot is not None
        self.editor.setEnabled(not frozen)
        self.title.setReadOnly(self.revision_of is not None)
        self.freeze_btn.setEnabled(not frozen and self.db_path is not None)
        self.export_btn.setEnabled(frozen)
        self.revise_btn.setEnabled(frozen)
        self.sample_btn.setEnabled(self.sample_mode)

    def calculate(self) -> None:
        if not self.db_path or self.snapshot:
            return
        try:
            with closing(connect(self.db_path, create=False)) as conn:
                evaluation, evidence = svc.analyze(conn, self.comparison())
            self.last_data = records(evaluation)
            self.details.setPlainText(
                json.dumps(json.loads(canonical(evidence)), indent=2, ensure_ascii=False)
            )
            self.render_results(self.last_data)
            self.notice.setText(
                "Calculated draft · scenario assumptions, not a forecast or investment recommendation. Freeze to archive."
            )
            self.tabs.setCurrentIndex(1)
        except (ValueError, RuntimeError, sqlite3.Error, OSError, ArithmeticError, KeyError) as exc:
            self.invalidate()
            W.QMessageBox.warning(self, "Comparison blocked", str(exc))

    def freeze_current(self, reason: str) -> repo.Snapshot:
        if self.db_path is None or self.snapshot:
            raise ValueError("Select an editable workspace comparison")
        with closing(connect(self.db_path, create=False)) as conn:
            snap = svc.freeze(
                conn, self.comparison(), comparison_id=self.revision_of, reason=reason
            )
        self.refresh_history()
        self.load_snapshot(snap.id)
        return snap

    def freeze_dialog(self) -> None:
        reason, ok = W.QInputDialog.getText(
            self,
            "Freeze immutable revision",
            "Reason / context",
            text="Initial comparison" if not self.revision_of else "",
        )
        if ok:
            try:
                self.freeze_current(reason)
            except (
                ValueError,
                RuntimeError,
                sqlite3.Error,
                OSError,
                ArithmeticError,
                KeyError,
            ) as exc:
                W.QMessageBox.warning(self, "Freeze failed", str(exc))

    def open_selected(self) -> None:
        if self.history.currentData():
            try:
                self.load_snapshot(self.history.currentData())
            except (
                ValueError,
                RuntimeError,
                sqlite3.Error,
                OSError,
                ArithmeticError,
                KeyError,
            ) as exc:
                W.QMessageBox.warning(self, "Snapshot unavailable", str(exc))

    def load_snapshot(self, snapshot_id: str) -> None:
        if self.db_path is None:
            return
        with closing(connect(self.db_path, create=False)) as conn:
            snap = repo.get(conn, snapshot_id)
        self.snapshot = snap
        self.revision_of = snap.comparison_id
        self.fill(comparison_from_json(snap.input_json))
        d = snap.data()
        self.last_data = d["results"]
        self.details.setPlainText(json.dumps(d["evidence"], indent=2, ensure_ascii=False))
        self.render_results(self.last_data)
        self.notice.setText(
            f"Frozen v{snap.revision_no} · {snap.result_sha256[:16]} · archived values, not live recalculation"
        )
        self.state()
        self.tabs.setCurrentIndex(1)

    def edit_revision(self) -> None:
        if self.snapshot:
            self.revision_of = self.snapshot.comparison_id
            self.snapshot = None
            self.invalidate()
            self.state()
            self.tabs.setCurrentIndex(0)

    def export_dialog(self) -> None:
        if self.db_path is None or self.snapshot is None:
            return
        folder = W.QFileDialog.getExistingDirectory(
            self, "Export frozen comparison into new folder"
        )
        if folder:
            try:
                with closing(connect(self.db_path, create=False)) as conn:
                    target = export(conn, self.snapshot, Path(folder))
                W.QMessageBox.information(self, "Frozen report exported", str(target))
            except (
                ValueError,
                RuntimeError,
                sqlite3.Error,
                OSError,
                ArithmeticError,
                KeyError,
            ) as exc:
                W.QMessageBox.warning(self, "Export failed", str(exc))

    def render_results(self, data: dict[str, Any]) -> None:
        w = self.result_table
        w.setRowCount(len(data["rows"]))
        metrics = ("quantity", "residual", "terminal", "hpr", "local_hpr", "annualized", "real")
        mapping = (
            "OPP.QUANTITY",
            "OPP.RESIDUAL",
            "OPP.WEALTH",
            "OPP.HPR",
            "OPP.LOCAL_HPR",
            "OPP.ANNUALIZED",
            "OPP.REAL",
        )
        for r, record in enumerate(data["rows"]):
            traces = {t["metric"]: t for t in record["traces"]}
            for i, key in enumerate(("name", "scenario", "access", "status")):
                put(w, r, i, record[key])
            for i, (key, metric) in enumerate(zip(metrics, mapping, strict=True)):
                item = put(w, r, i + 4, display(record[key], i >= 3))
                trace = traces.get(metric)
                if trace is not None:
                    bind_cell(item, deserialize_trace(canonical(trace)))
            put(w, r, 11, "; ".join(record["warnings"]))
        w.resizeColumnsToContents()
        w.setColumnWidth(0, 190)
        w.setColumnWidth(11, 280)
        v = self.relative_table
        v.setRowCount(len(data["relative"]))
        for r, record in enumerate(data["relative"]):
            traces = {t["metric"]: t for t in record["traces"]}
            for i, k in enumerate(
                ("scenario", "stock", "benchmark", "spread", "break_even", "warning")
            ):
                item = put(v, r, i, display(record[k]) if i in (3, 4) else record[k])
                if i in (3, 4):
                    trace = traces.get("OPP.SPREAD" if i == 3 else "OPP.BREAK_EVEN")
                    if trace:
                        bind_cell(item, deserialize_trace(canonical(trace)))
        v.resizeColumnsToContents()
        self.render_chart()

    def render_chart(self) -> None:
        rows = self.last_data["rows"]
        grouped: dict[str, dict[str, Any]] = {}
        for r in rows:
            if (
                r["status"] == "Ready"
                and r["access"] == "Verified available"
                and r["hpr"] is not None
            ):
                grouped.setdefault(r["asset_id"], {})[r["scenario"]] = r
        grouped = {k: v for k, v in grouped.items() if all(n in v for n in SCENARIOS)}
        chart = C.QChart()
        chart.setTheme(
            C.QChart.ChartTheme.ChartThemeDark
            if self.theme == "dark"
            else C.QChart.ChartTheme.ChartThemeLight
        )
        if grouped:
            series = C.QBarSeries()
            ids = list(grouped)
            for name in SCENARIOS:
                bars = C.QBarSet(name)
                for key in ids:
                    bars.append(float(grouped[key][name]["hpr"]) * 100)

                def clicked(index: int, scenario: str = name) -> None:
                    if 0 <= index < len(ids):
                        row = grouped[ids[index]][scenario]
                        trace = next(t for t in row["traces"] if t["metric"] == "OPP.HPR")
                        inspect(
                            self,
                            deserialize_trace(canonical(trace)),
                            display(row["hpr"], True),
                            self.db_path,
                        )

                bars.clicked.connect(clicked)
                series.append(bars)
            chart.addSeries(series)
            chart.createDefaultAxes()
            for axis in chart.axes(Qt.Orientation.Horizontal):
                chart.removeAxis(axis)
            x = C.QBarCategoryAxis()
            x.append([f"{i + 1}. {grouped[key]['Base']['name'][:22]}" for i, key in enumerate(ids)])
            chart.addAxis(x, Qt.AlignmentFlag.AlignBottom)
            series.attachAxis(x)
        else:
            chart.setTitle("No complete verified-available scenario group")
        old = self.chart.chart()
        self.chart.setChart(chart)
        if old is not None:
            old.deleteLater()
