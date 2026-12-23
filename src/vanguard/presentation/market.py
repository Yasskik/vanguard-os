"""Private Bank market and macro workspaces using authoritative local research records."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6 import QtWidgets as W
from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QScatterSeries,
    QValueAxis,
)

from vanguard.application import market as svc
from vanguard.domain.engine.market import (
    FREQUENCIES,
    MACRO_KINDS,
    MARKET_KINDS,
    DenominationEvent,
    Observation,
    ResearchValue,
    Series,
    convert_fx,
    decimal_value,
    normalize_index,
    usable,
)
from vanguard.domain.engine.trace_adapters import research_trace
from vanguard.infrastructure.db import connect, transaction
from vanguard.infrastructure.repositories import companies_repo, forecast_repo, market_repo
from vanguard.presentation.formula_inspector import bind_cell, enable_table_inspector

METRICS = {
    "MARKET.CAP": "Market cap",
    "MARKET.PE": "P/E",
    "MARKET.PB": "P/B",
    "MARKET.YIELD": "Dividend yield",
    "FS.ROE": "ROE",
    "FS.NET_MARGIN": "Net margin",
    "FS.GROSS_MARGIN": "Gross margin",
    "BANK.NPL": "Bank NPL",
    "BANK.COVERAGE": "Bank coverage",
    "BANK.NIM": "Bank NIM",
    "BANK.CAR": "Bank CAR",
}


def _label(text: str, name: str = "panelTitle") -> W.QLabel:
    label = W.QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    return label


def _button(text: str, callback: Callable[[], None]) -> W.QPushButton:
    btn = W.QPushButton(text)
    btn.clicked.connect(callback)
    return btn


def _combo(entries: list[tuple[str, str]]) -> W.QComboBox:
    combo = W.QComboBox()
    for title, key in entries:
        combo.addItem(title, key)
    return combo


def _value(value: Decimal | None, unit: str = "") -> str:
    if value is None:
        return "N/A"
    if unit == "fraction":
        return f"{value * 100:,.2f}%"
    return f"{value:,.2f}" + ("x" if unit == "x" else "")


class NumberItem(W.QTableWidgetItem):
    def __init__(self, value: Decimal | None, unit: str = "") -> None:
        super().__init__(_value(value, unit))
        self.number = value
        self.setTextAlignment(
            QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
        )

    def __lt__(self, other: W.QTableWidgetItem) -> bool:
        if isinstance(other, NumberItem):
            if self.number is None:
                return False
            if other.number is None:
                return True
            return self.number < other.number
        return super().__lt__(other)


def _table(headers: list[str]) -> W.QTableWidget:
    table = W.QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectItems)
    table.horizontalHeader().setSectionResizeMode(W.QHeaderView.ResizeMode.Interactive)
    table.setAlternatingRowColors(False)
    table.setMinimumHeight(100)
    return table


def _dialog_fields(
    parent: W.QWidget,
    title: str,
    fields: list[tuple[str, str]],
    choices: dict[str, list[str]] | None = None,
) -> dict[str, str] | None:
    dialog = W.QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.resize(510, 450)
    layout = W.QVBoxLayout(dialog)
    scroll = W.QScrollArea()
    scroll.setWidgetResizable(True)
    inner = W.QWidget()
    form = W.QFormLayout(inner)
    editors: dict[str, W.QLineEdit | W.QComboBox] = {}
    for key, default in fields:
        if choices and key in choices:
            ctrl = W.QComboBox()
            ctrl.addItems(choices[key])
            ctrl.setCurrentText(default)
            editors[key] = ctrl
        else:
            field = W.QLineEdit(default)
            field.setMaxLength(1000)
            editors[key] = field
        form.addRow(key.replace("_", " ").capitalize(), editors[key])
    scroll.setWidget(inner)
    layout.addWidget(scroll)
    buttons = W.QDialogButtonBox(
        W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec() != W.QDialog.DialogCode.Accepted:
        return None
    return {
        k: (v.text().strip() if isinstance(v, W.QLineEdit) else v.currentText())
        for k, v in editors.items()
    }


def _style_chart(chart: QChart, theme: str) -> None:
    ink = QtGui.QColor("#ECE7DC" if theme == "dark" else "#161A20")
    chart.setBackgroundBrush(QtGui.QColor("#1E1D1B" if theme == "dark" else "#FFFFFF"))
    chart.setTitleBrush(ink)
    chart.setMargins(QtCore.QMargins(4, 4, 4, 4))
    chart.legend().setLabelColor(ink)
    chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
    for axis in chart.axes():
        axis.setLabelsColor(ink)
        font = axis.labelsFont()
        font.setPointSize(8)
        axis.setLabelsFont(font)
        axis.setLinePenColor(ink)
        axis.setTitleBrush(ink)
    chart.legend().hide()


def _axis(
    chart: QChart, title: str, lo: float, hi: float, orientation: QtCore.Qt.AlignmentFlag
) -> QValueAxis:
    axis = QValueAxis()
    axis.setTitleText(title)
    if lo == hi:
        pad = max(abs(lo) * 0.1, 0.01)
        lo -= pad
        hi += pad
    axis.setRange(lo, hi)
    axis.setLabelFormat("%.3g")
    axis.setTickCount(4)
    chart.addAxis(axis, orientation)
    return axis


class ResearchPage(W.QWidget):
    """Reusable observation desk. Every definition is independent; no inferred data."""

    changed = QtCore.Signal()
    value_selected = QtCore.Signal(object)

    def __init__(self, macro: bool) -> None:
        super().__init__()
        self.macro = macro
        self.db_path: Path | None = None
        self.theme = "light"
        self.definitions: dict[str, Series] = {}
        self.records: list[Observation] = []
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(_label("Economic series" if macro else "Market observations"))
        self.info = _label("Manual, sourced observations · no live feed", "kvKey")
        layout.addWidget(self.info)
        row = W.QHBoxLayout()
        self.series = W.QComboBox()
        self.series.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.series.setMinimumContentsLength(12)
        self.series.currentIndexChanged.connect(self.refresh_records)
        row.addWidget(self.series, 1)
        row.addWidget(_button("New series", self.add_series))
        row.addWidget(_button("Record", self.add_observation))
        row.addWidget(_button("Revise", lambda: self.add_observation(True)))
        layout.addLayout(row)
        row = W.QHBoxLayout()
        self.cutoff = W.QLineEdit(date.today().isoformat())
        self.cutoff.setAccessibleName("Observation release cutoff")
        self.cutoff.setMaximumWidth(110)
        self.cutoff.editingFinished.connect(self.refresh_records)
        row.addWidget(W.QLabel("As of"))
        row.addWidget(self.cutoff)
        self.history = W.QCheckBox("Revisions")
        self.history.toggled.connect(self.refresh_records)
        row.addWidget(self.history)
        row.addStretch()
        row.addWidget(_button("Import CSV/XLSX", self.import_file))
        row.addWidget(_button("Export CSV", self.export_file))
        layout.addLayout(row)
        if macro:
            row = W.QHBoxLayout()
            row.addWidget(_button("FX / CPI calculator", self.calculate))
            row.addWidget(_button("Denomination events", self.denomination))
            row.addWidget(_button("Scenario input", self.scenario_input))
            layout.addLayout(row)
        self.meta = _label("No series selected", "kvKey")
        layout.addWidget(self.meta)
        self.table = _table(["Date", "Released", "Value", "Scale", "Status", "Revision", "Source"])
        self.table.cellClicked.connect(self.inspect_record)
        layout.addWidget(self.table, 2)
        self.chart = QChartView()
        self.chart.setMinimumHeight(185)
        self.chart.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        layout.addWidget(self.chart, 2)
        self.detail = _label(
            "Select an observation to inspect its exact value and source.", "kvKey"
        )
        layout.addWidget(self.detail)

    def _conn(self) -> sqlite3.Connection:
        if self.db_path is None:
            raise ValueError("No workspace")
        return connect(self.db_path, create=False)

    def _error(self, exc: Exception) -> None:
        self.detail.setText(str(exc))

    def set_workspace(self, db: Path, sample_mode: bool) -> None:
        switched = self.db_path != db
        self.db_path = db
        if switched:
            self.cutoff.setText("2026-01-15" if sample_mode else date.today().isoformat())
            self.detail.setText("Select an observation to inspect source and exact value.")
        self.load_series()

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.render_chart()

    def load_series(self) -> None:
        if self.db_path is None:
            return
        selected = self.series.currentData()
        with closing(self._conn()) as conn:
            data = [
                s for s in market_repo.list_series(conn) if (s.security_id is None) == self.macro
            ]
        self.definitions = {s.id: s for s in data}
        self.series.blockSignals(True)
        self.series.clear()
        for s in data:
            self.series.addItem(s.name, s.id)
        index = self.series.findData(selected)
        if index >= 0:
            self.series.setCurrentIndex(index)
        self.series.blockSignals(False)
        self.refresh_records()

    def selected(self) -> Series | None:
        return self.definitions.get(str(self.series.currentData()))

    def refresh_records(self) -> None:
        definition = self.selected()
        self.records = []
        self.table.setRowCount(0)
        if definition is None:
            self.meta.setText("No series. Create a sourced definition to begin.")
            self.render_chart()
            return
        self.meta.setText(
            f"{definition.definition} · {definition.frequency} · {definition.geography} · {definition.unit} · {definition.denomination or definition.index_base or definition.purpose}"
        )
        try:
            cutoff = self.cutoff.text()
            date.fromisoformat(cutoff)
            with closing(self._conn()) as conn:
                self.records = market_repo.observations(
                    conn, definition.id, as_of=cutoff, history=self.history.isChecked()
                )
            self.table.setRowCount(len(self.records))
            for i, r in enumerate(self.records):
                texts = [
                    r.observed,
                    r.released,
                    str(r.value_text or "N/A"),
                    str(r.scale),
                    "Verified" if r.verified else "Review",
                    str(r.revision),
                    r.source,
                ]
                for j, text in enumerate(texts):
                    cell = W.QTableWidgetItem(text)
                    cell.setToolTip(text)
                    self.table.setItem(i, j, cell)
            self.render_chart()
        except (ValueError, sqlite3.Error) as exc:
            self._error(exc)

    def render_chart(self) -> None:
        chart = QChart()
        series_def = self.selected()
        # Scatter only: no interpolation, no forward-fill, no joining missing records.
        active = {r.observed: r for r in self.records}
        points = [r for r in active.values() if r.verified and r.value is not None]
        if series_def and points:
            scatter = QScatterSeries()
            scatter.setColor(QtGui.QColor("#B7657D" if self.theme == "dark" else "#781D35"))
            origin = date.fromisoformat(points[0].observed)
            coords = [
                ((date.fromisoformat(r.observed) - origin).days, float(r.value))
                for r in points
                if r.value is not None
            ]
            for x, y in coords:
                scatter.append(x, y)
            chart.addSeries(scatter)
            xaxis = _axis(
                chart,
                f"Days from {origin.isoformat()}",
                float(min(x for x, _ in coords)),
                float(max(x for x, _ in coords)),
                QtCore.Qt.AlignmentFlag.AlignBottom,
            )
            xaxis.setLabelFormat("%.0f")
            yaxis = _axis(
                chart,
                series_def.unit,
                min(y for _, y in coords),
                max(y for _, y in coords),
                QtCore.Qt.AlignmentFlag.AlignLeft,
            )
            scatter.attachAxis(xaxis)
            scatter.attachAxis(yaxis)
            chart.setTitle("Verified observations · exact dates and values in table")
        else:
            chart.setTitle("No verified observations")
        _style_chart(chart, self.theme)
        self.chart.setChart(chart)

    def inspect_record(self, row: int, _col: int) -> None:
        if 0 <= row < len(self.records):
            r = self.records[row]
            self.detail.setText(
                f"{r.observed} · release {r.released} · {r.value_text} × {r.scale} = {r.value} · revision {r.revision} · {r.source} · ID {r.id} · {r.reason}"
            )
            definition = self.selected()
            if definition:
                from vanguard.domain.engine.results import MetricStatus

                self.value_selected.emit(
                    ResearchValue(
                        "OBSERVATION",
                        r.value,
                        definition.unit,
                        MetricStatus.READY if usable(r, self.cutoff.text()) else MetricStatus.NA,
                        f"{r.value_text} × {r.scale}",
                        (r.id,),
                        r.reason,
                    )
                )

    def add_series(self) -> None:
        if self.db_path is None:
            return
        try:
            security_id = None
            if not self.macro:
                with closing(self._conn()) as conn:
                    securities = {
                        f"{i.legal_name_en} / {s.share_class} / {s.id[:8]}": s.id
                        for i in companies_repo.list_issuers(conn)
                        for s in companies_repo.list_securities(conn, i.id)
                        if s.archived_at is None
                    }
                if not securities:
                    raise ValueError("Create a company and security first")
                chosen, ok = W.QInputDialog.getItem(
                    self, "Security", "Security", list(securities), editable=False
                )
                if not ok:
                    return
                security_id = securities[chosen]
            kinds = list(MACRO_KINDS if self.macro else MARKET_KINDS)
            kind, ok = W.QInputDialog.getItem(self, "Series type", "Type", kinds, editable=False)
            if not ok:
                return
            defaults = [
                ("name", ""),
                ("definition", ""),
                ("frequency", "annual" if kind in ("eps", "dps", "cpi") else "daily"),
                ("geography", ""),
                (
                    "unit",
                    "index points"
                    if kind == "cpi"
                    else "shares"
                    if kind in ("shares", "volume")
                    else "",
                ),
                ("currency", ""),
                ("denomination", ""),
            ]
            if self.macro and kind == "fx":
                defaults += [
                    ("quote_base", ""),
                    ("quote_counter", ""),
                    ("quote_base_regime", ""),
                    ("quote_counter_regime", ""),
                    ("purpose", "research"),
                ]
            if kind == "cpi":
                defaults += [("index_base", "")]
            if not self.macro:
                defaults += [("market", ""), ("basis", "unadjusted")]
            data = _dialog_fields(
                self, "New immutable series definition", defaults, {"frequency": list(FREQUENCIES)}
            )
            if data is None:
                return
            new = Series(id="", kind=kind, security_id=security_id, **data)
            with closing(self._conn()) as conn, transaction(conn):
                created = market_repo.create_series(conn, new)
            self.load_series()
            self.series.setCurrentIndex(self.series.findData(created.id))
            self.changed.emit()
        except (ValueError, sqlite3.Error) as exc:
            self._error(exc)

    def add_observation(self, revise: bool = False) -> None:
        definition = self.selected()
        if definition is None:
            self.detail.setText("Create or select a series first.")
            return
        prior = (
            self.records[self.table.currentRow()]
            if revise and 0 <= self.table.currentRow() < len(self.records)
            else None
        )
        if revise and prior is None:
            self.detail.setText("Select original observation to revise.")
            return
        fields = [
            ("observed", prior.observed if prior else date.today().isoformat()),
            ("released", date.today().isoformat()),
            ("value", prior.value_text or "" if prior else ""),
            ("scale", str(prior.scale) if prior else "1"),
            ("source", ""),
            ("verified", "No"),
        ]
        if revise:
            fields.append(("reason", ""))
        data = _dialog_fields(
            self,
            "Revise observation" if revise else "Record observation",
            fields,
            {"verified": ["No", "Yes"]},
        )
        if data is None:
            return
        try:
            if prior and data["observed"] != prior.observed:
                raise ValueError("A revision cannot change observation date.")
            obs = Observation(
                "",
                definition.id,
                data["observed"],
                data["released"],
                data["value"] or None,
                int(data["scale"]),
                data["source"],
                data["verified"] == "Yes",
                reason=data.get("reason", ""),
            )
            with closing(self._conn()) as conn, transaction(conn):
                market_repo.record_observation(
                    conn, obs, as_of=date.today().isoformat(), revise=revise
                )
            self.refresh_records()
            self.changed.emit()
        except (ValueError, ArithmeticError, sqlite3.Error) as exc:
            self._error(exc)

    def import_file(self) -> None:
        definition = self.selected()
        if definition is None:
            self.detail.setText("Select series before importing.")
            return
        path, _ = W.QFileDialog.getOpenFileName(
            self, "Import observations", "", "CSV / Excel (*.csv *.xlsx)"
        )
        if not path:
            return
        stage = svc.stage_file(Path(path), definition, as_of=date.today().isoformat())
        if stage.errors:
            self.detail.setText("; ".join(stage.errors[:5]))
            return
        preview = "\n".join(
            f"{r.observed}: {r.value_text} × {r.scale} ({'verified' if r.verified else 'review'})"
            for r in stage.items[:12]
        )
        if (
            W.QMessageBox.question(
                self,
                "Review staged observations",
                f"{len(stage.items)} rows; first 12:\n{preview}\nConfirm source/values before atomic import.",
            )
            != W.QMessageBox.StandardButton.Yes
        ):
            return
        try:
            with closing(self._conn()) as conn:
                svc.commit_stage(conn, stage, as_of=date.today().isoformat())
            self.refresh_records()
            self.changed.emit()
        except (ValueError, sqlite3.Error) as exc:
            self._error(exc)

    def export_file(self) -> None:
        definition = self.selected()
        if definition:
            path, _ = W.QFileDialog.getSaveFileName(
                self, "Export observations", "observations.csv", "CSV (*.csv)"
            )
            if path:
                try:
                    svc.export_observations(
                        Path(path), definition, self.records, self.cutoff.text()
                    )
                    self.detail.setText(f"Exported {len(self.records)} observation records.")
                except OSError as exc:
                    self._error(exc)

    def calculate(self) -> None:
        definition = self.selected()
        if definition is None or definition.kind not in ("fx", "cpi"):
            self.detail.setText("Select an FX or CPI series.")
            return
        active = {
            r.observed: r
            for r in {r.observed: r for r in self.records}.values()
            if usable(r, self.cutoff.text())
        }
        if not active:
            self.detail.setText("No verified released observations.")
            return
        dates = list(active)
        fields = [("amount", "100"), ("date", dates[-1])]
        choices = {"date": dates}
        if definition.kind == "fx":
            fields += [("direction", "base to counter"), ("max_age_days", "7")]
            choices["direction"] = ["base to counter", "counter to base"]
        else:
            fields += [("base_date", dates[0])]
            choices["base_date"] = dates
        data = _dialog_fields(
            self, "Analytical calculation (no accounting restatement)", fields, choices
        )
        if data is None:
            return
        try:
            amount = decimal_value(data["amount"])
            if definition.kind == "fx":
                forward = data["direction"] == "base to counter"
                val = convert_fx(
                    amount,
                    definition,
                    active[data["date"]],
                    from_currency=definition.quote_base if forward else definition.quote_counter,
                    to_currency=definition.quote_counter if forward else definition.quote_base,
                    from_regime=definition.quote_base_regime
                    if forward
                    else definition.quote_counter_regime,
                    to_regime=definition.quote_counter_regime
                    if forward
                    else definition.quote_base_regime,
                    purpose=definition.purpose,
                    as_of=self.cutoff.text(),
                    max_age=int(data["max_age_days"]),
                )
            else:
                val = normalize_index(
                    amount,
                    definition,
                    active[data["base_date"]],
                    active[data["date"]],
                    as_of=self.cutoff.text(),
                )
            self.show_value(val)
        except (ValueError, ArithmeticError) as exc:
            self._error(exc)

    def show_value(self, val: ResearchValue) -> None:
        self.detail.setText(
            f"{val.formula} = {val.value if val.value is not None else 'N/A'} {val.unit} · {val.status.value} · {val.reason} · inputs {' / '.join(val.inputs)}"
        )
        self.value_selected.emit(val)

    def denomination(self) -> None:
        try:
            with closing(self._conn()) as conn:
                events = market_repo.list_events(conn)
            items = [
                f"{e.currency} {e.old_regime} → {e.new_regime} ({e.effective}, factor {e.new_per_old})"
                for e in events
            ]
            chosen, ok = W.QInputDialog.getItem(
                self,
                "Denomination events",
                "Select a sourced event or create one",
                ["New event", *items],
                editable=False,
            )
            if not ok:
                return
            if chosen == "New event":
                data = _dialog_fields(
                    self,
                    "Record denomination event",
                    [
                        (k, "")
                        for k in (
                            "currency",
                            "old_regime",
                            "new_regime",
                            "effective",
                            "new_per_old",
                            "source",
                        )
                    ],
                )
                if data:
                    with closing(self._conn()) as conn, transaction(conn):
                        market_repo.create_event(
                            conn,
                            DenominationEvent(
                                "",
                                data["currency"],
                                data["old_regime"],
                                data["new_regime"],
                                data["effective"],
                                decimal_value(data["new_per_old"]),
                                data["source"],
                            ),
                        )
                    self.detail.setText(
                        "Sourced denomination event stored; no original facts modified."
                    )
            else:
                event = events[items.index(chosen)]
                data = _dialog_fields(
                    self,
                    "Explicit conversion",
                    [("amount", "100"), ("direction", "old → new")],
                    {"direction": ["old → new", "new → old"]},
                )
                if data:
                    forward = data["direction"] == "old → new"
                    self.show_value(
                        event.convert(
                            decimal_value(data["amount"]),
                            event.old_regime if forward else event.new_regime,
                            event.new_regime if forward else event.old_regime,
                            self.cutoff.text(),
                        )
                    )
        except (ValueError, ArithmeticError, sqlite3.Error) as exc:
            self._error(exc)

    def scenario_input(self) -> None:
        definition = self.selected()
        if definition is None or not 0 <= self.table.currentRow() < len(self.records):
            self.detail.setText("Select a dated verified observation first.")
            return
        obs = self.records[self.table.currentRow()]
        if not usable(obs, self.cutoff.text()):
            self.detail.setText("Observation must be verified and released.")
            return
        try:
            with closing(self._conn()) as conn:
                candidates = [
                    (i, sc)
                    for i in companies_repo.list_issuers(conn)
                    if i.model_type == "corporate"
                    for sc in forecast_repo.list_scenarios(conn, i.id)
                    if forecast_repo.latest_scenario_revision(conn, sc.id)
                ]
                labels = {
                    f"{i.legal_name_en} / {sc.name} ({sc.id})": (i.id, sc.id)
                    for i, sc in candidates
                }
                if not labels:
                    raise ValueError("Open and run a corporate scenario in valuation first.")
                key = "interest_rate" if definition.kind == "interest" else "revenue_growth"
                if (
                    definition.kind not in ("interest", "gdp", "inflation")
                    or definition.unit != "fraction"
                ):
                    raise ValueError(
                        "Only fraction-valued interest, GDP or inflation assumptions can be linked."
                    )
                data = _dialog_fields(
                    self,
                    "New corporate scenario revision — replace all years for selected key",
                    [("scenario", next(iter(labels))), ("assumption", key), ("rationale", "")],
                    {"scenario": list(labels), "assumption": [key]},
                )
                if data is None:
                    return
                issuer, scenario = labels[data["scenario"]]
                if (
                    W.QMessageBox.question(
                        self,
                        "Confirm assumption revision",
                        f"Use {obs.value} as {key} for all forecast years? This is an owner assumption, not a forecast of the market. Existing revisions are retained.",
                    )
                    != W.QMessageBox.StandardButton.Yes
                ):
                    return
                revision = svc.link_scenario_input(
                    conn,
                    issuer_id=issuer,
                    scenario_id=scenario,
                    series_id=definition.id,
                    observation_id=obs.id,
                    as_of=self.cutoff.text(),
                    key=key,
                    rationale=data["rationale"],
                )
                self.detail.setText(
                    f"Created scenario revision {revision}. Refresh valuation to review the forecast."
                )
        except (ValueError, sqlite3.Error, ArithmeticError) as exc:
            self._error(exc)


class ScreenerPage(W.QWidget):
    value_selected = QtCore.Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.db_path: Path | None = None
        self.theme = "light"
        self.result_screen: svc.Screen | None = None
        root = W.QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        self.tabs = W.QTabWidget()
        root.addWidget(self.tabs)
        overview = W.QWidget()
        self.tabs.addTab(overview, "Peer screen")
        layout = W.QVBoxLayout(overview)
        layout.addWidget(_label("Comparable market research"))
        row = W.QHBoxLayout()
        self.as_of = W.QLineEdit(date.today().isoformat())
        self.as_of.setMaximumWidth(105)
        self.period = W.QLineEdit(f"{date.today().year - 1}-12-31")
        self.period.setMaximumWidth(105)
        self.max_age = W.QSpinBox()
        self.max_age.setRange(0, 365)
        self.max_age.setValue(7)
        for label, widget in [
            ("As of", self.as_of),
            ("FY end", self.period),
            ("Max age (d)", self.max_age),
        ]:
            row.addWidget(W.QLabel(label))
            row.addWidget(widget)
        row.addStretch()
        layout.addLayout(row)
        row = W.QHBoxLayout()
        self.sector = W.QComboBox()
        self.model = _combo([("All models", ""), ("Corporate", "corporate"), ("Bank", "bank")])
        self.market = W.QComboBox()
        self.currency = W.QComboBox()
        self.watch = W.QCheckBox("Watchlist")
        for widget in (self.sector, self.model, self.market, self.currency, self.watch):
            row.addWidget(widget)
        layout.addLayout(row)
        row = W.QHBoxLayout()
        self.metric_combo = _combo([(name, key) for key, name in METRICS.items()])
        self.metric_combo.setCurrentIndex(self.metric_combo.findData("MARKET.PE"))
        row.addWidget(self.metric_combo, 1)
        row.addWidget(_button("Run screen", self.refresh))
        row.addWidget(_button("Save filter", self.save_filter))
        row.addWidget(_button("Load", self.load_filter))
        row.addWidget(_button("Columns", self.columns))
        row.addWidget(_button("CSV", self.export))
        layout.addLayout(row)
        self.summary = _label("Select criteria and run screen.", "kvKey")
        layout.addWidget(self.summary)
        self.table = _table(
            [
                "Security",
                "Sector",
                "Model",
                "Price",
                "Currency",
                "Price date",
                "Age (d)",
                "Volume",
                *METRICS.values(),
                "Status / exclusion",
            ]
        )
        self.table.setSortingEnabled(True)
        enable_table_inspector(self.table, lambda: self.db_path)
        self.table.horizontalHeader().setSectionsMovable(True)
        self.table.cellClicked.connect(self.inspect)
        layout.addWidget(self.table, 2)
        row = W.QHBoxLayout()
        self.chart_kind = _combo([("Peer bars", "bar"), ("Metric vs market cap", "scatter")])
        self.chart_kind.currentIndexChanged.connect(self.render_chart)
        row.addWidget(self.chart_kind)
        row.addStretch()
        layout.addLayout(row)
        self.chart = QChartView()
        self.chart.setMinimumHeight(185)
        layout.addWidget(self.chart, 2)
        self.detail = _label("Dated observations are not executable quotes.", "kvKey")
        self.detail.setMinimumHeight(32)
        self.detail.setMaximumHeight(40)
        layout.addWidget(self.detail)
        self.desk = ResearchPage(False)
        self.desk.changed.connect(self.refresh)
        self.tabs.addTab(self.desk, "Observations")

    def _conn(self) -> sqlite3.Connection:
        if self.db_path is None:
            raise ValueError("No workspace")
        return connect(self.db_path, create=False)

    def set_workspace(self, db: Path, sample_mode: bool) -> None:
        switched = self.db_path != db
        self.db_path = db
        if switched:
            self.as_of.setText("2025-12-31" if sample_mode else date.today().isoformat())
            self.period.setText("2024-12-31" if sample_mode else f"{date.today().year - 1}-12-31")
        self.desk.set_workspace(db, sample_mode)
        self.refresh()

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.desk.set_theme(theme)
        self.render_chart()

    def filters(self) -> dict[str, str | int]:
        return {
            "as_of": self.as_of.text(),
            "period_end": self.period.text(),
            "max_age": self.max_age.value(),
            "sector": str(self.sector.currentData() or ""),
            "model": str(self.model.currentData() or ""),
            "market": str(self.market.currentData() or ""),
            "currency": str(self.currency.currentData() or ""),
            "watched": int(self.watch.isChecked()),
            "metric": str(self.metric_combo.currentData()),
        }

    def refresh(self) -> None:
        if self.db_path is None:
            return
        try:
            with closing(self._conn()) as conn:
                issuers = companies_repo.list_issuers(conn)
                definitions = market_repo.list_series(conn)
                for combo, caption, items in (
                    (self.sector, "All sectors", {i.sector for i in issuers}),
                    (self.market, "All markets", {s.market for s in definitions if s.market}),
                    (
                        self.currency,
                        "All currencies",
                        {s.currency for s in definitions if s.kind == "price" and s.currency},
                    ),
                ):
                    old = combo.currentData()
                    combo.clear()
                    combo.addItem(caption, "")
                    for item in sorted(items):
                        combo.addItem(item, item)
                    ix = combo.findData(old)
                    if ix >= 0:
                        combo.setCurrentIndex(ix)
                f = self.filters()
                self.result_screen = svc.build_screen(
                    conn,
                    as_of=str(f["as_of"]),
                    period_end=str(f["period_end"]),
                    max_age=int(f["max_age"]),
                    sector=str(f["sector"]),
                    model=str(f["model"]),
                    market=str(f["market"]),
                    currency=str(f["currency"]),
                    watched=bool(f["watched"]),
                    metric=str(f["metric"]),
                )
            self.paint_screen()
        except (ValueError, sqlite3.Error) as exc:
            self.result_screen = None
            self.table.setRowCount(0)
            self.summary.setText(str(exc))
            self.render_chart()

    def paint_screen(self) -> None:
        screen = self.result_screen
        if screen is None:
            return
        self.summary.setText(
            f"{len(screen.rows)} securities · comparable sample {len(screen.eligible_ids)} · excluded {len(screen.excluded)} · median {_value(screen.median)} · dated {screen.as_of}"
        )
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(screen.rows))
        for i, row in enumerate(screen.rows):
            vals = [
                W.QTableWidgetItem(f"{row.ticker} · {row.name}"),
                W.QTableWidgetItem(row.sector),
                W.QTableWidgetItem(row.model),
                NumberItem(row.price),
                W.QTableWidgetItem(row.currency),
                W.QTableWidgetItem(row.price_date),
                NumberItem(Decimal(row.age) if row.age is not None else None),
                NumberItem(row.volume),
            ]
            for mid in METRICS:
                v = row.values.get(mid)
                cell = NumberItem(v.value if v else None, v.unit if v else "")
                if v:
                    cell.setToolTip(
                        f"{v.formula} · exact {v.value} {v.unit} · {v.status.value}\n{v.reason}\nInput IDs {' / '.join(v.inputs)}"
                    )
                if v:
                    bind_cell(cell, research_trace(v))
                vals.append(cell)
            vals.append(
                W.QTableWidgetItem(screen.excluded.get(row.security_id, row.reason or row.status))
            )
            for j, table_item in enumerate(vals):
                table_item.setData(QtCore.Qt.ItemDataRole.UserRole, row.security_id)
                if not table_item.toolTip():
                    table_item.setToolTip(table_item.text())
                self.table.setItem(i, j, table_item)
        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        # Put the chosen metric and exclusion status beside the security rather than off-screen.
        preferred = [0, 8 + list(METRICS).index(screen.metric), self.table.columnCount() - 1, 3, 5]
        for visual, logical in enumerate(preferred):
            header.moveSection(header.visualIndex(logical), visual)
        self.table.setColumnWidth(0, 160)
        self.table.setColumnWidth(preferred[1], 100)
        self.table.setColumnWidth(preferred[2], 210)
        self.render_chart()

    def inspect(self, row: int, col: int) -> None:
        if self.result_screen is None:
            return
        item = self.table.item(row, col)
        if item is None:
            return
        target = next(
            (
                r
                for r in self.result_screen.rows
                if r.security_id == item.data(QtCore.Qt.ItemDataRole.UserRole)
            ),
            None,
        )
        if target is None:
            return
        mid = list(METRICS)[col - 8] if 8 <= col < 8 + len(METRICS) else "MARKET.PRICE"
        val = target.values.get(mid)
        pct = self.result_screen.percentiles.get(target.security_id)
        if val:
            self.detail.setText(
                f"{target.name} · {val.formula} = {val.value} {val.unit} · {val.status.value} · {val.reason}"
                + (
                    f" · peer percentile {_value(pct, 'fraction')}"
                    if pct is not None and mid == self.result_screen.metric
                    else ""
                )
            )
            self.detail.setToolTip(f"{val.formula}; {val.reason}; inputs {' / '.join(val.inputs)}")
            self.value_selected.emit(val)

    def render_chart(self) -> None:
        chart = QChart()
        if self.result_screen is None:
            chart.setTitle("No comparable data")
        else:
            screen = self.result_screen
            rows = [r for r in screen.rows if r.security_id in screen.eligible_ids]
            points = [
                (r, r.values[screen.metric].value)
                for r in rows
                if r.values[screen.metric].value is not None
            ]
            chart.setTitle(f"{METRICS.get(screen.metric, screen.metric)} · sample {len(points)}")
            if points and str(self.chart_kind.currentData()) == "bar":
                bars = QBarSet("Peers")
                bars.setColor(QtGui.QColor("#B7657D" if self.theme == "dark" else "#781D35"))
                for _, v in points:
                    if v is not None:
                        bars.append(float(v))
                series = QBarSeries()
                series.append(bars)
                chart.addSeries(series)
                x = QBarCategoryAxis()
                x.append([r.ticker or r.name[:12] for r, _ in points])
                chart.addAxis(x, QtCore.Qt.AlignmentFlag.AlignBottom)
                numeric = [float(v) for _, v in points if v is not None]
                y = _axis(
                    chart,
                    points[0][0].values[screen.metric].unit,
                    min(0, min(numeric)),
                    max(0, max(numeric)),
                    QtCore.Qt.AlignmentFlag.AlignLeft,
                )
                series.attachAxis(x)
                series.attachAxis(y)
            elif points:
                scatter = QScatterSeries()
                coords = [
                    (float(cap.value), float(v))
                    for r, v in points
                    if (cap := r.values.get("MARKET.CAP")) is not None
                    and cap.value is not None
                    and cap.status.value == "Ready"
                    and v is not None
                ]
                if coords:
                    for xval, yval in coords:
                        scatter.append(xval, yval)
                    chart.addSeries(scatter)
                    xaxis = _axis(
                        chart,
                        "Market cap",
                        min(x for x, _ in coords),
                        max(x for x, _ in coords),
                        QtCore.Qt.AlignmentFlag.AlignBottom,
                    )
                    yaxis = _axis(
                        chart,
                        points[0][0].values[screen.metric].unit,
                        min(y for _, y in coords),
                        max(y for _, y in coords),
                        QtCore.Qt.AlignmentFlag.AlignLeft,
                    )
                    scatter.attachAxis(xaxis)
                    scatter.attachAxis(yaxis)
                    chart.setTitle(f"Comparable pairs · n={len(coords)}")
                else:
                    chart.setTitle("No comparable cap / metric pairs")
        _style_chart(chart, self.theme)
        self.chart.setChart(chart)

    def columns(self) -> None:
        dialog = W.QDialog(self)
        dialog.setWindowTitle("Visible columns")
        layout = W.QVBoxLayout(dialog)
        for index in range(self.table.columnCount()):
            header = self.table.horizontalHeaderItem(index)
            check = W.QCheckBox(header.text() if header else str(index))
            check.setChecked(not self.table.isColumnHidden(index))
            check.toggled.connect(
                lambda checked, i=index: self.table.setColumnHidden(i, not checked)
            )
            layout.addWidget(check)
        layout.addWidget(_button("Done", dialog.accept))
        dialog.exec()

    def save_filter(self) -> None:
        name, ok = W.QInputDialog.getText(self, "Save filter", "Filter name")
        if ok and name.strip():
            with closing(self._conn()) as conn, transaction(conn):
                market_repo.save_screen(conn, name, self.filters())
            self.detail.setText("Filter saved in current workspace.")

    def load_filter(self) -> None:
        with closing(self._conn()) as conn:
            saved = market_repo.list_screens(conn)
        if not saved:
            self.detail.setText("No saved filters.")
            return
        name, ok = W.QInputDialog.getItem(
            self, "Load filter", "Saved filter", list(saved), editable=False
        )
        if ok:
            f = saved[name]
            self.as_of.setText(str(f["as_of"]))
            self.period.setText(str(f["period_end"]))
            self.max_age.setValue(int(f["max_age"]))
            for combo, key in [
                (self.sector, "sector"),
                (self.model, "model"),
                (self.market, "market"),
                (self.currency, "currency"),
                (self.metric_combo, "metric"),
            ]:
                ix = combo.findData(f[key])
                combo.setCurrentIndex(max(0, ix))
            self.watch.setChecked(bool(f["watched"]))
            self.refresh()

    def export(self) -> None:
        if self.result_screen:
            path, _ = W.QFileDialog.getSaveFileName(
                self, "Export screen", "screener.csv", "CSV (*.csv)"
            )
            if path:
                try:
                    svc.export_screen(Path(path), self.result_screen)
                except OSError as exc:
                    self.detail.setText(str(exc))
