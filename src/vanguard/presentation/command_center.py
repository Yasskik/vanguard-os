"""Overview-integrated read-model panel with explicit navigation and portfolio dates."""

from __future__ import annotations

import json
from collections import Counter
from contextlib import closing
from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path

from PySide6 import QtCore
from PySide6 import QtWidgets as W

from vanguard.application.dashboard import Dashboard, build_dashboard
from vanguard.domain.engine.trace_adapters import portfolio_trace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.repositories import portfolio_repo
from vanguard.presentation.formula_inspector import inspect
from vanguard.presentation.market import _button, _table


class CommandCenter(W.QWidget):
    route = QtCore.Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.db: Path | None = None
        self.result: Dashboard | None = None
        root = W.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        header = W.QLabel("Research command center")
        header.setObjectName("cardTitle")
        root.addWidget(header)
        nav = W.QHBoxLayout()
        for label, target in (
            ("Companies", "Companies"),
            ("Data Desk", "Data Desk"),
            ("Research", "Research"),
            ("Academy", "Academy"),
        ):
            nav.addWidget(_button(label, partial(self.route.emit, target, "")))
        root.addLayout(nav)
        self.pipeline = W.QLabel("No issuers")
        self.pipeline.setWordWrap(True)
        root.addWidget(self.pipeline)
        self.coverage = _table(["Issuer", "Sector", "Current stage", "Issues"])
        self.coverage.setMinimumHeight(88)
        self.coverage.setMaximumHeight(185)
        self.coverage.cellDoubleClicked.connect(self.coverage_route)
        root.addWidget(self.coverage)
        self.portfolio = W.QComboBox()
        self.portfolio.setMinimumContentsLength(12)
        self.portfolio.setSizeAdjustPolicy(
            W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        root.addWidget(self.portfolio)
        dates = W.QHBoxLayout()
        self.start = W.QLineEdit()
        self.end = W.QLineEdit()
        for label, field in (("From", self.start), ("As of", self.end)):
            dates.addWidget(W.QLabel(label))
            field.setMaximumWidth(110)
            dates.addWidget(field)
        dates.addWidget(_button("Refresh", self.refresh))
        dates.addWidget(_button("Open", self.open_portfolio))
        dates.addWidget(_button("ⓘ NAV", partial(self.inspect_metric, "PF.NAV")))
        dates.addWidget(_button("ⓘ TWR", partial(self.inspect_metric, "PF.TWR")))
        dates.addStretch()
        root.addLayout(dates)
        self.balance = W.QLabel("No portfolio selected")
        self.balance.setWordWrap(True)
        self.balance.setObjectName("kvValue")
        root.addWidget(self.balance)
        self.issue_title = W.QLabel("Attention")
        self.issue_title.setObjectName("panelTitle")
        root.addWidget(self.issue_title)
        self.issues = _table(["Issue", "Details", "Open"])
        self.issues.setMinimumHeight(70)
        self.issues.setMaximumHeight(180)
        self.issues.cellDoubleClicked.connect(self.issue_route)
        root.addWidget(self.issues)
        self.message = W.QLabel("")
        self.message.setWordWrap(True)
        root.addWidget(self.message)
        self.portfolio.currentIndexChanged.connect(self.refresh)

    def set_workspace(self, db: Path, sample: bool) -> None:
        switched = self.db != db
        self.db = db
        if switched:
            self.start.setText("2025-12-27" if sample else date.today().isoformat())
            self.end.setText("2025-12-30" if sample else date.today().isoformat())
        current = self.portfolio.currentData()
        with closing(connect(db, create=False)) as conn:
            choices = portfolio_repo.list_portfolios(conn)
            if switched:
                row = conn.execute(
                    "SELECT value FROM setting WHERE key='dashboard.filters'"
                ).fetchone()
                if row:
                    try:
                        cfg = json.loads(row[0])
                        self.start.setText(cfg["start"])
                        self.end.setText(cfg["end"])
                        current = cfg["portfolio"]
                    except (KeyError, ValueError, TypeError):
                        pass
        self.portfolio.blockSignals(True)
        self.portfolio.clear()
        if not choices:
            self.portfolio.addItem("No portfolio yet", "")
        for p in choices:
            self.portfolio.addItem(p.name, p.id)
        index = self.portfolio.findData(current)
        if index >= 0:
            self.portfolio.setCurrentIndex(index)
        self.portfolio.blockSignals(False)
        self.refresh()

    @staticmethod
    def fill(t: W.QTableWidget, rows: list[list[str]]) -> None:
        t.setRowCount(len(rows))
        t.setFixedHeight(min(180, max(68, 36 + 31 * len(rows))))
        t.horizontalHeader().setSectionResizeMode(1, W.QHeaderView.ResizeMode.Stretch)
        t.horizontalHeader().setSectionResizeMode(0, W.QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setSectionResizeMode(
            t.columnCount() - 1, W.QHeaderView.ResizeMode.ResizeToContents
        )
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                cell = W.QTableWidgetItem(text)
                cell.setToolTip(text)
                t.setItem(i, j, cell)

    def refresh(self, *_: object) -> None:
        if self.db is None:
            return
        try:
            with closing(connect(self.db, create=False)) as conn:
                report = build_dashboard(
                    conn,
                    as_of=self.end.text(),
                    start=self.start.text(),
                    portfolio_id=str(self.portfolio.currentData() or ""),
                )
                conn.execute(
                    "INSERT INTO setting(key,value) VALUES ('dashboard.filters',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (
                        json.dumps(
                            {
                                "start": self.start.text(),
                                "end": self.end.text(),
                                "portfolio": str(self.portfolio.currentData() or ""),
                            }
                        ),
                    ),
                )
            self.result = report
            counts = Counter(c.stage for c in report.coverage)
            self.pipeline.setText(
                "Current coverage · "
                + (
                    " · ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
                    or "No issuers. Add one in Companies."
                )
            )
            self.fill(
                self.coverage,
                [[c.name, c.sector, c.stage, str(c.unresolved)] for c in report.coverage],
            )
            self.fill(self.issues, [[a.title, a.detail, a.route] for a in report.attention])
            self.issue_title.setText(f"Attention · {len(report.attention)} issue(s)")
            p = report.portfolio

            def money(v: Decimal | None) -> str:
                return "N/A" if v is None else f"{v:,.2f}"

            self.balance.setText(
                f"{p.as_of} · {p.currency} · {p.status}\nNAV {money(p.nav)}  |  Cash {money(p.cash)}  |  Covered {money(p.covered)}\nExact TWR {p.twr:.2%}"
                if p and p.twr is not None
                else f"{p.as_of} · {p.currency} · {p.status}\nNAV {money(p.nav)}  |  Cash {money(p.cash)}  |  Covered {money(p.covered)}\nExact TWR N/A"
                if p
                else "No portfolio yet. Open Portfolio to create one."
            )
            if p and p.sectors:
                self.balance.setText(
                    self.balance.text()
                    + "\nSector exposure: "
                    + " · ".join(f"{label} {money(amount)}" for label, amount in p.sectors)
                )
            self.message.setText(
                "Portfolio and price checks use the selected dates; issuer coverage is current stored status. Double-click any row to navigate."
            )
        except (ValueError, ArithmeticError) as exc:
            self.result = None
            self.balance.setText("Portfolio valuation unavailable")
            self.pipeline.setText("Coverage unavailable for invalid filter")
            self.fill(self.coverage, [])
            self.fill(self.issues, [])
            self.message.setText(str(exc))

    def inspect_metric(self, metric: str) -> None:
        p = self.result.portfolio if self.result else None
        trace = next((t for t in p.traces if t.metric == metric), None) if p else None
        if trace is not None:
            inspect(self, portfolio_trace(trace), db_path=self.db)
        else:
            self.message.setText("Calculation unavailable for the selected portfolio and dates.")

    def open_portfolio(self) -> None:
        self.route.emit("Portfolio", str(self.portfolio.currentData() or ""))

    def coverage_route(self, row: int, _column: int) -> None:
        if self.result and row < len(self.result.coverage):
            self.route.emit("Companies", self.result.coverage[row].issuer_id)

    def issue_route(self, row: int, _column: int) -> None:
        if self.result and row < len(self.result.attention):
            a = self.result.attention[row]
            self.route.emit(a.route, a.record_id)
