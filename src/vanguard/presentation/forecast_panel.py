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
from vanguard.infrastructure.db import connect
from vanguard.presentation.academy_card import AcademyLessonDialog


def _fmt(val: Decimal | None, places: int = 2) -> str:
    if val is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(val.quantize(q), "f")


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

        bar = QtWidgets.QHBoxLayout()
        self.scenario_lbl = QtWidgets.QLabel("Scenario: —")
        self.scenario_lbl.setObjectName("sectionTitle")
        bar.addWidget(self.scenario_lbl, 1)
        self.status_lbl = QtWidgets.QLabel("Status: —")
        bar.addWidget(self.status_lbl)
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

        split = QtWidgets.QSplitter()
        split.setOrientation(Qt.Orientation.Horizontal)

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
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        root.addWidget(split, 1)

        note = QtWidgets.QLabel(
            "Forecasts are assumptions, not facts. Negative cash is shown as a shortfall "
            "(Qualified) — never auto-financed. Unreconciled history cannot be Ready."
        )
        note.setWordWrap(True)
        note.setObjectName("kvKey")
        root.addWidget(note)

    def set_workspace(self, db_path: Path) -> None:
        self._db_path = db_path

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
            f"Scenario: {b.scenario.name} ({b.scenario.kind}) · rev {b.revision.revision_no} · "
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
                "N/A" if a.value is None else format(a.value, "f"),
                a.unit,
                a.basis,
                a.source_or_rationale,
            ]
            for c, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                if a.value is None:
                    item.setForeground(QtGui.QBrush(QtGui.QColor("#B94B50")))
                self.asm_table.setItem(r, c, item)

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
                self.fc_table.setItem(r, c + 1, item)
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
