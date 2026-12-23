"""Forecast sub-panel inside Financials: scenarios, assumptions, three-statement projection."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.forecast import (
    ForecastBundle,
    demo_hand_calc_assumptions,
    ensure_base_scenario,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace_adapters import FORECAST_SPECS, forecast_trace
from vanguard.infrastructure.db import connect
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.formula_inspector import bind_cell, enable_table_inspector


def _fmt(val: Decimal | None, places: int = 2) -> str:
    if val is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(val.quantize(q), "f")


def _display_assumption(value: Decimal | None, unit: str) -> str:
    """Rounded display text only; the stored/computed Decimal keeps full precision.

    Rates/fractions: up to 6 decimals. Days: up to 2 decimals. Money: 2 decimals.
    Trailing zeros are trimmed but at least 2 decimals are kept (0.10, 73.0).
    """
    if value is None:
        return "N/A"
    u = unit.strip().lower()
    if "day" in u:
        places = 2
    elif u in {"fraction", "ratio", "rate", "percent", "%"}:
        places = 6
    else:
        places = 2
    q = value.quantize(Decimal(1).scaleb(-places))
    text = format(q, "f")
    if "." in text:
        whole, frac = text.split(".")
        frac = frac.rstrip("0")
        while len(frac) < 2:
            frac += "0"
        text = f"{whole}.{frac}"
    else:
        text = f"{text}.00"
    if q == 0:
        text = text.lstrip("-")
    return text


def _scenario_text(name: str, kind: str) -> str:
    if name.strip().casefold() == kind.strip().casefold():
        return name
    return f"{name} ({kind})"


FORECAST_LINES: list[tuple[str, str]] = [
    ("revenue", "Revenue"),
    ("cogs", "COGS"),
    ("opex", "Operating expenses"),
    ("ebit", "EBIT"),
    ("interest", "Interest"),
    ("tax", "Tax"),
    ("net_income", "Net income"),
    ("receivables", "Receivables"),
    ("inventory", "Inventory"),
    ("payables", "Payables"),
    ("depreciation", "Depreciation"),
    ("capex", "Capex"),
    ("net_fixed_assets", "Net fixed assets"),
    ("debt", "Debt"),
    ("dividends", "Dividends"),
    ("equity", "Equity"),
    ("cash", "Cash"),
    ("total_assets", "Total assets"),
    ("total_liabilities", "Total liabilities"),
    ("cfo", "CFO"),
    ("cfi", "CFI"),
    ("cff", "CFF"),
    ("fcff", "FCFF"),
]


class ForecastPanel(QtWidgets.QWidget):
    """Scenario-driven annual three-statement forecast (Level 04)."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._issuer_id: str = ""
        self._bundle: ForecastBundle | None = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 8, 0, 0)
        root.setSpacing(8)

        # Heading on its own full-width row (wraps instead of clipping); status and
        # actions on the row below, right-aligned.
        self.scenario_lbl = QtWidgets.QLabel("Scenario: —")
        self.scenario_lbl.setObjectName("sectionTitle")
        self.scenario_lbl.setWordWrap(True)
        root.addWidget(self.scenario_lbl)
        bar = QtWidgets.QHBoxLayout()
        self.status_lbl = QtWidgets.QLabel("Status: —")
        bar.addWidget(self.status_lbl)
        bar.addStretch(1)
        self.learn_btn = QtWidgets.QPushButton("Learn: FCFF")
        self.learn_btn.clicked.connect(lambda: self._learn("CORP.FCFF"))
        bar.addWidget(self.learn_btn)
        self.refresh_btn = QtWidgets.QPushButton("Run / Refresh")
        self.refresh_btn.clicked.connect(self._reload)
        bar.addWidget(self.refresh_btn)
        root.addLayout(bar)

        self.warn_lbl = QtWidgets.QLabel("")
        self.warn_lbl.setWordWrap(True)
        self.warn_lbl.setObjectName("kvKey")
        root.addWidget(self.warn_lbl)

        self.split = split = QtWidgets.QSplitter()
        split.setOrientation(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        # Assumptions table
        left = QtWidgets.QWidget()
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(QtWidgets.QLabel("Assumptions (provenance)"))
        self.asm_table = QtWidgets.QTableWidget()
        self.asm_table.setColumnCount(5)
        self.asm_table.setHorizontalHeaderLabels(
            ["Key", "Value", "Unit", "Basis", "Source / rationale"]
        )
        self.asm_table.horizontalHeader().setStretchLastSection(True)
        self.asm_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.asm_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        ll.addWidget(self.asm_table)
        self._left = left
        split.addWidget(left)

        # Forecast grid
        right = QtWidgets.QWidget()
        rl = QtWidgets.QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(QtWidgets.QLabel("Annual three-statement forecast"))
        self.fc_table = QtWidgets.QTableWidget()
        self.fc_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.fc_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        rl.addWidget(self.fc_table)
        self._right = right
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        # Scroll area so that, when the panel is narrow and the tables are stacked,
        # both tables keep a readable height and the user scrolls instead of
        # seeing them squashed to two rows.
        self.tables_scroll = QtWidgets.QScrollArea()
        self.tables_scroll.setWidgetResizable(True)
        self.tables_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.tables_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tables_scroll.setWidget(split)
        root.addWidget(self.tables_scroll, 1)

        note = QtWidgets.QLabel(
            "Forecasts are assumptions, not facts. Negative cash is shown as a shortfall "
            "(Qualified) — never auto-financed. Unreconciled history cannot be Ready."
        )
        note.setWordWrap(True)
        note.setObjectName("kvKey")
        root.addWidget(note)

    def set_workspace(self, db_path: Path) -> None:
        self._db_path = db_path

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_layout_mode()

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        self._apply_layout_mode()

    def _apply_layout_mode(self) -> None:
        """Stack assumptions above the forecast grid when the panel is narrow."""
        # Stack when narrow, or when side by side would clip table columns
        # (each table needs roughly half the width; below ~1000 px columns
        # such as Basis, Source / rationale and the last forecast year are cut).
        narrow = self.width() < 1000
        want = Qt.Orientation.Vertical if narrow else Qt.Orientation.Horizontal
        if self.split.orientation() == want:
            return
        self.split.setOrientation(want)
        if narrow:
            self._left.setMinimumHeight(230)
            self._right.setMinimumHeight(300)
        else:
            self._left.setMinimumHeight(0)
            self._right.setMinimumHeight(0)

    def select_issuer(self, issuer_id: str) -> None:
        self._issuer_id = issuer_id
        self._reload()

    def _reload(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        conn = connect(self._db_path, create=False)
        try:
            self._bundle = ensure_base_scenario(
                conn,
                self._issuer_id,
                assumptions=demo_hand_calc_assumptions(),
                horizon=5,
            )
        except Exception as exc:  # noqa: BLE001 — surface to UI
            self.warn_lbl.setText(f"Forecast unavailable: {exc}")
            self._bundle = None
            return
        finally:
            conn.close()
        self._render()

    def _render(self) -> None:
        b = self._bundle
        if b is None:
            return
        self.scenario_lbl.setText(
            f"Scenario: {_scenario_text(b.scenario.name, b.scenario.kind)} · "
            f"rev {b.revision.revision_no} · "
            f"base FY{b.result.base_year} · {b.result.horizon}y · {b.result.currency}"
        )
        color = {
            MetricStatus.READY: "#177653",
            MetricStatus.QUALIFIED: "#8A6A12",
            MetricStatus.BLOCKED: "#B94B50",
            MetricStatus.STALE: "#8A6A12",
            MetricStatus.NA: "#5C6570",
        }.get(b.result.status, "#5C6570")
        self.status_lbl.setText(f"Status: {b.result.status.value}")
        self.status_lbl.setStyleSheet(f"font-weight: 700; color: {color};")

        warns = list(b.result.warnings)
        for y in b.result.years:
            warns.extend(f"FY{y.year}: {w}" for w in y.warnings)
        self.warn_lbl.setText(" · ".join(warns) if warns else "No warnings.")

        # Assumptions
        self.asm_table.setRowCount(len(b.assumptions))
        for r, a in enumerate(b.assumptions):
            vals = [
                a.key,
                _display_assumption(a.value, a.unit),
                a.unit,
                a.basis,
                a.source_or_rationale,
            ]
            for c, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                item.setToolTip(v)
                if a.value is None:
                    item.setForeground(QtGui.QBrush(QtGui.QColor("#B94B50")))
                if c == 1 and a.value is not None:
                    full = format(a.value, "f")
                    item.setToolTip(
                        f"Full precision: {full} {a.unit}\n"
                        "(display rounded; calculations use full precision)"
                    )
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.asm_table.setItem(r, c, item)
        self.asm_table.resizeColumnsToContents()

        # Forecast grid
        years = [y.year for y in b.result.years]
        self.fc_table.setColumnCount(1 + len(years))
        self.fc_table.setHorizontalHeaderLabels(["Line", *[f"FY{y}" for y in years]])
        self.fc_table.setRowCount(len(FORECAST_LINES) + 2)
        for r, (attr, label) in enumerate(FORECAST_LINES):
            self.fc_table.setItem(r, 0, QtWidgets.QTableWidgetItem(label))
            for c, y in enumerate(b.result.years):
                val = getattr(y, attr)
                item = QtWidgets.QTableWidgetItem(_fmt(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if y.cash_shortfall and attr == "cash":
                    item.setForeground(QtGui.QBrush(QtGui.QColor("#B94B50")))
                    item.setToolTip("Cash shortfall — no automatic financing")
                if not y.balance_ok and attr in {"total_assets", "total_liabilities", "equity"}:
                    item.setForeground(QtGui.QBrush(QtGui.QColor("#B94B50")))
                if attr in FORECAST_SPECS:
                    bind_cell(item, forecast_trace(b.result, y, attr))
                self.fc_table.setItem(r, c + 1, item)
        enable_table_inspector(self.fc_table, lambda: self._db_path)
        # Balance / status rows
        br = len(FORECAST_LINES)
        self.fc_table.setItem(br, 0, QtWidgets.QTableWidgetItem("Balance OK"))
        self.fc_table.setItem(br + 1, 0, QtWidgets.QTableWidgetItem("Year status"))
        for c, y in enumerate(b.result.years):
            self.fc_table.setItem(
                br, c + 1, QtWidgets.QTableWidgetItem("Yes" if y.balance_ok else "No")
            )
            self.fc_table.setItem(br + 1, c + 1, QtWidgets.QTableWidgetItem(y.status.value))
        self.fc_table.resizeColumnsToContents()

    def _learn(self, metric_id: str) -> None:
        if self._db_path is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            dlg = AcademyLessonDialog(conn, metric_id, live_result=None, parent=self)
            dlg.exec()
        finally:
            conn.close()
