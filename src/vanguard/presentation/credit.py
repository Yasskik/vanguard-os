"""Credit tab: dossier, schedule, coverage, scenarios, memo — Private Bank look."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.credit import (
    CreditWorkspaceBundle,
    build_credit_workspace,
    export_credit_trace_csv,
    persist_credit_run,
)
from vanguard.infrastructure.credit_pdf import write_credit_memo_pdf
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.repositories import credit_repo
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.valuation import FlowLayout


def _fmt(x: Decimal | None, places: int = 2) -> str:
    if x is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(x.quantize(q), "f")


def _fmt_x(x: Decimal | None) -> str:
    if x is None:
        return "N/A"
    return f"{x.quantize(Decimal('0.000001'))}x"


class CreditPage(QtWidgets.QWidget):
    """Live Credit workstation tab (Level 06)."""

    metric_selected = QtCore.Signal(str)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._workspace_dir: Path | None = None
        self._issuer_id: str | None = None
        self._sample_mode = True
        self._bundle: CreditWorkspaceBundle | None = None
        self._case = "Base"
        self._dark = False

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._scroll = QtWidgets.QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QtWidgets.QWidget()
        self._scroll.setWidget(content)
        outer.addWidget(self._scroll)
        root = QtWidgets.QVBoxLayout(content)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        hdr = QtWidgets.QHBoxLayout()
        self.title_lbl = QtWidgets.QLabel("Credit")
        self.title_lbl.setObjectName("pageTitle")
        hdr.addWidget(self.title_lbl, 1)
        self.badge_lbl = QtWidgets.QLabel("HYPOTHETICAL")
        self.badge_lbl.setObjectName("kvKey")
        self.badge_lbl.setWordWrap(True)
        hdr.addWidget(self.badge_lbl)
        root.addLayout(hdr)

        actions = FlowLayout(spacing=8)
        self.btn_base = QtWidgets.QPushButton("Base")
        self.btn_base.setObjectName("subtleBtn")
        self.btn_base.clicked.connect(lambda: self._set_case("Base"))
        actions.addWidget(self.btn_base)
        self.btn_adverse = QtWidgets.QPushButton("Adverse")
        self.btn_adverse.setObjectName("subtleBtn")
        self.btn_adverse.clicked.connect(lambda: self._set_case("Adverse"))
        actions.addWidget(self.btn_adverse)
        self.btn_memo = QtWidgets.QPushButton("Credit memo PDF")
        self.btn_memo.setObjectName("primaryBtn")
        self.btn_memo.clicked.connect(self._save_memo)
        actions.addWidget(self.btn_memo)
        self.btn_learn = QtWidgets.QPushButton("Learn")
        self.btn_learn.setObjectName("subtleBtn")
        self.btn_learn.clicked.connect(self._open_learn)
        actions.addWidget(self.btn_learn)
        root.addLayout(actions)

        self.warn_lbl = QtWidgets.QLabel("")
        self.warn_lbl.setWordWrap(True)
        self.warn_lbl.setObjectName("kvKey")
        root.addWidget(self.warn_lbl)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("creditSubTabs")
        self.dossier_view = QtWidgets.QTextEdit()
        self.dossier_view.setReadOnly(True)
        self.schedule_table = QtWidgets.QTableWidget(0, 6)
        self.schedule_table.setHorizontalHeaderLabels(
            ["Date", "Opening", "Interest", "Principal", "Debt service", "Closing"]
        )
        self.schedule_table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.schedule_table.setWordWrap(True)
        self.schedule_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.schedule_table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.coverage_table = QtWidgets.QTableWidget(0, 6)
        self.coverage_table.setHorizontalHeaderLabels(
            ["Year", "CFADS unadj", "CFADS adj", "Debt service", "DSCR unadj", "DSCR adj"]
        )
        self.coverage_table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.coverage_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.coverage_table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.scenarios_view = QtWidgets.QTextEdit()
        self.scenarios_view.setReadOnly(True)
        self.memo_view = QtWidgets.QTextEdit()
        self.memo_view.setPlaceholderText("Owner verdict (free text — never auto approve/decline)")
        self.tabs.addTab(self.dossier_view, "Dossier")
        self.tabs.addTab(self.schedule_table, "Schedule")
        self.tabs.addTab(self.coverage_table, "Coverage")
        self.tabs.addTab(self.scenarios_view, "Scenarios")
        self.tabs.addTab(self.memo_view, "Memo")
        root.addWidget(self.tabs, 1)

        self.empty_lbl = QtWidgets.QLabel("No credit dossier yet")
        self.empty_lbl.setObjectName("kvKey")
        self.empty_lbl.setWordWrap(True)
        root.addWidget(self.empty_lbl)

    def set_theme(self, name: str) -> None:
        self._dark = name == "dark"

    def set_workspace(self, db_path: Path, workspace_dir: Path, sample_mode: bool = True) -> None:
        self._db_path = db_path
        self._workspace_dir = workspace_dir
        self._sample_mode = sample_mode
        self.reload()

    def select_issuer(self, issuer_id: str) -> None:
        self._issuer_id = issuer_id
        self.reload()

    def _set_case(self, case: str) -> None:
        self._case = case
        self.reload()

    def reload(self) -> None:
        if self._db_path is None or self._issuer_id is None:
            self._bundle = None
            self._render_empty("Select a company to open Credit")
            return
        conn = connect(self._db_path, create=False)
        try:
            factor = Decimal("0.8") if self._case == "Adverse" else None
            self._bundle = build_credit_workspace(
                conn,
                self._issuer_id,
                sample_mode=self._sample_mode,
                case_name=self._case,
                adverse_cfads_factor=factor,
            )
            if self._bundle.available and self._bundle.dossier is not None:
                persist_credit_run(conn, self._bundle, case_name=self._case)
        finally:
            conn.close()
        self._render()

    def _render_empty(self, msg: str) -> None:
        self.empty_lbl.setText(msg)
        self.empty_lbl.show()
        self.tabs.hide()
        self.badge_lbl.setText("")
        self.warn_lbl.setText("")

    def _render(self) -> None:
        b = self._bundle
        if b is None:
            self._render_empty("No credit data")
            return
        if not b.available:
            self._render_empty(b.unavailable_reason)
            return
        if b.dossier is None:
            self._render_empty("No credit dossier yet")
            return
        self.empty_lbl.hide()
        self.tabs.show()
        self.badge_lbl.setText(b.lending_label.upper())
        self.warn_lbl.setText(b.adverse_note or ("SAMPLE MODE" if b.sample_mode else ""))

        # Dossier
        fac = b.facility
        dossier_lines = [
            f"Borrower: {b.issuer_name} ({b.issuer_code})",
            f"Label: {b.lending_label}",
            f"Purpose: {b.dossier.purpose}",
            f"Currency: {b.dossier.currency}",
            f"Profile: {b.dossier.borrower_profile}",
            f"Collateral: {b.dossier.collateral_notes}",
            f"Seniority: {b.dossier.seniority}",
        ]
        if fac:
            dossier_lines += [
                "",
                f"Facility: {fac.name}",
                f"Principal: {fac.principal_text} {fac.currency}",
                f"Draw date: {fac.draw_date}",
                f"Instalments: {fac.instalments} ({fac.frequency})",
                f"Rate: {fac.annual_rate_text} ({fac.rate_type})",
                f"Amortization: {fac.amortization_type}",
                f"Source / rationale: {fac.source_or_rationale}",
            ]
        self.dossier_view.setPlainText("\n".join(dossier_lines))

        # Schedule
        self.schedule_table.setRowCount(0)
        if b.schedule:
            self.schedule_table.setRowCount(len(b.schedule.lines))
            for i, ln in enumerate(b.schedule.lines):
                vals = [
                    ln.payment_date,
                    _fmt(ln.opening),
                    _fmt(ln.interest),
                    _fmt(ln.principal),
                    _fmt(ln.debt_service),
                    _fmt(ln.closing),
                ]
                for j, v in enumerate(vals):
                    item = QtWidgets.QTableWidgetItem(v)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.schedule_table.setItem(i, j, item)

        # Coverage
        self.coverage_table.setRowCount(len(b.coverage))
        for i, pc in enumerate(b.coverage):
            vals = [
                pc.period_label,
                _fmt(pc.cfads.unadjusted),
                _fmt(pc.cfads.adjusted),
                _fmt(pc.debt_service),
                _fmt_x(pc.dscr.unadjusted_dscr),
                _fmt_x(pc.dscr.adjusted_dscr),
            ]
            for j, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.coverage_table.setItem(i, j, item)

        # Scenarios
        scen = [
            f"Case: {self._case}",
            b.adverse_note or "Base case uses linked Level 04 forecast CFADS.",
            "",
        ]
        scen.append("Covenants:")
        if not b.covenants:
            scen.append("  No covenant threshold entered")
        for c in b.covenants:
            scen.append(
                f"  {c.name}: {c.status} (actual {_fmt_x(c.actual)}, threshold {_fmt_x(c.threshold)})"
            )
            scen.append(f"    {c.note}")
        self.scenarios_view.setPlainText("\n".join(scen))

    def _save_memo(self) -> None:
        if self._bundle is None or self._workspace_dir is None or self._bundle.dossier is None:
            return
        reports = self._workspace_dir / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        pdf_path = reports / f"{self._bundle.issuer_code}_credit_memo.pdf"
        csv_path = reports / f"{self._bundle.issuer_code}_credit_memo.csv"
        digest = write_credit_memo_pdf(
            pdf_path,
            self._bundle,
            owner_verdict=self.memo_view.toPlainText(),
        )
        export_credit_trace_csv(csv_path, self._bundle)
        conn = connect(self._db_path, create=False)  # type: ignore[arg-type]
        try:
            credit_repo.save_credit_snapshot(
                conn,
                dossier_id=self._bundle.dossier.id,
                lending_label=self._bundle.lending_label,
                run_id=None,
                assumptions={"case": self._case},
                as_of="",
                pdf_path=str(pdf_path),
                csv_path=str(csv_path),
                xlsx_path="",
                sha256=digest,
                model_version="1.0.0",
                registry_version="1.3.0",
            )
            conn.commit()
        finally:
            conn.close()
        self.warn_lbl.setText(f"Saved credit memo: {pdf_path.name}")

    def _open_learn(self) -> None:
        if self._db_path is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            dlg = AcademyLessonDialog(conn, "CREDIT.DSCR", parent=self)
            dlg.exec()
        finally:
            conn.close()
