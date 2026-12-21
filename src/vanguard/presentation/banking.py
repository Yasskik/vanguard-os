"""Banking tab: profile, stress, findings — Private Bank look."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.bank_stress import BankStressBundle, run_demo_stress_suite
from vanguard.application.bank_valuation import BankValuationView, run_demo_bank_valuation
from vanguard.application.banking import BankWorkspaceBundle, build_bank_workspace
from vanguard.application.workspaces import _repo_fixtures_dir
from vanguard.domain.engine.results import MetricStatus
from vanguard.infrastructure.bank_pdf import write_bank_report_pdf
from vanguard.infrastructure.db import connect
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.theme import tokens_for
from vanguard.presentation.valuation import FlowLayout

KPI_ORDER = (
    "BANK.NIM",
    "BANK.ROE",
    "BANK.NPL",
    "BANK.COVERAGE",
    "BANK.LOAN_DEPOSIT",
    "BANK.CAR",
)


def _fmt_dec(x: Decimal | None, places: int = 2) -> str:
    if x is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(x.quantize(q), "f")


class BankingPage(QtWidgets.QWidget):
    """Live Banking workstation tab (Level 05)."""

    metric_selected = QtCore.Signal(object)  # BankMetricResult

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._workspace_dir: Path | None = None
        self._issuer_id: str | None = None
        self._sample_mode = True
        self._bundle: BankWorkspaceBundle | None = None
        self._stress: BankStressBundle | None = None
        self._valuation: BankValuationView | None = None
        self._dark = False

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        hdr = QtWidgets.QHBoxLayout()
        self.title_lbl = QtWidgets.QLabel("Banking")
        self.title_lbl.setObjectName("pageTitle")
        hdr.addWidget(self.title_lbl, 1)
        self.variant_lbl = QtWidgets.QLabel("")
        self.variant_lbl.setObjectName("kvKey")
        self.variant_lbl.setWordWrap(True)
        hdr.addWidget(self.variant_lbl, 1)
        root.addLayout(hdr)

        actions = FlowLayout(spacing=8)
        self.btn_stress = QtWidgets.QPushButton("Run stress")
        self.btn_stress.setObjectName("subtleBtn")
        self.btn_stress.clicked.connect(self._run_stress)
        actions.addWidget(self.btn_stress)

        self.btn_valuation = QtWidgets.QPushButton("Bank valuation")
        self.btn_valuation.setObjectName("subtleBtn")
        self.btn_valuation.clicked.connect(self._run_valuation)
        actions.addWidget(self.btn_valuation)

        self.btn_report = QtWidgets.QPushButton("Bank report PDF")
        self.btn_report.setObjectName("primaryBtn")
        self.btn_report.clicked.connect(self._save_report)
        actions.addWidget(self.btn_report)

        self.btn_learn = QtWidgets.QPushButton("Learn")
        self.btn_learn.setObjectName("subtleBtn")
        self.btn_learn.clicked.connect(self._open_learn)
        actions.addWidget(self.btn_learn)
        root.addLayout(actions)

        self.warn_lbl = QtWidgets.QLabel("")
        self.warn_lbl.setWordWrap(True)
        self.warn_lbl.setObjectName("kvKey")
        root.addWidget(self.warn_lbl)

        # KPI strip
        self.kpi_row = QtWidgets.QHBoxLayout()
        self.kpi_row.setSpacing(8)
        self._kpi_cards: dict[str, QtWidgets.QLabel] = {}
        for kid in KPI_ORDER:
            card = QtWidgets.QFrame()
            card.setObjectName("surfaceCard")
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(2)
            name = QtWidgets.QLabel(kid.replace("BANK.", ""))
            name.setObjectName("kvKey")
            val = QtWidgets.QLabel("—")
            val.setObjectName("kpiValue")
            val.setWordWrap(False)
            val.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            cl.addWidget(name)
            cl.addWidget(val)
            self._kpi_cards[kid] = val
            self.kpi_row.addWidget(card, 1)
        root.addLayout(self.kpi_row)

        self.subtabs = QtWidgets.QTabWidget()
        self.subtabs.setObjectName("innerTabs")

        # Profile
        profile = QtWidgets.QWidget()
        pl = QtWidgets.QVBoxLayout(profile)
        self.evidence = QtWidgets.QTableWidget(0, 6)
        self.evidence.setHorizontalHeaderLabels(
            ["Raw label", "Account", "Value", "Currency", "Period", "Source note"]
        )
        self.evidence.horizontalHeader().setStretchLastSection(True)
        self.evidence.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.evidence.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.evidence.itemSelectionChanged.connect(self._on_evidence_selected)
        pl.addWidget(self.evidence)
        self.capital_lbl = QtWidgets.QLabel("")
        self.capital_lbl.setWordWrap(True)
        self.capital_lbl.setObjectName("kvKey")
        pl.addWidget(self.capital_lbl)
        self.subtabs.addTab(profile, "Profile")

        # Stress
        stress_w = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(stress_w)
        self.stress_note = QtWidgets.QLabel("Educational scenario — not a supervisory stress test.")
        self.stress_note.setObjectName("kvKey")
        self.stress_note.setWordWrap(True)
        sl.addWidget(self.stress_note)
        self.stress_table = QtWidgets.QTableWidget(0, 4)
        self.stress_table.setHorizontalHeaderLabels(["Line", "Base", "Adverse", "Favorable"])
        self.stress_table.horizontalHeader().setStretchLastSection(True)
        self.stress_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        sl.addWidget(self.stress_table)
        self.stress_car = QtWidgets.QLabel("")
        self.stress_car.setWordWrap(True)
        self.stress_car.setObjectName("kvKey")
        sl.addWidget(self.stress_car)
        self.subtabs.addTab(stress_w, "Stress")

        # Findings
        findings = QtWidgets.QWidget()
        fl = QtWidgets.QVBoxLayout(findings)
        prompts = [
            "Recurring income drivers",
            "Earnings quality",
            "Funding concentration",
            "FX and credit exposure",
            "Missing evidence",
            "What would change the thesis",
            "Strengths (owner)",
            "Risks (owner)",
        ]
        self._finding_edits: dict[str, QtWidgets.QPlainTextEdit] = {}
        for p in prompts:
            fl.addWidget(QtWidgets.QLabel(p))
            edit = QtWidgets.QPlainTextEdit()
            edit.setPlaceholderText("Your notes — not advice")
            edit.setMaximumHeight(56)
            self._finding_edits[p] = edit
            fl.addWidget(edit)
        fl.addStretch(1)
        self.subtabs.addTab(findings, "Findings")

        # Valuation (bank methods summary inside Banking for convenience)
        val_w = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(val_w)
        self.val_summary = QtWidgets.QLabel("Run bank valuation to see DDM / RI results.")
        self.val_summary.setWordWrap(True)
        self.val_summary.setObjectName("kvKey")
        vl.addWidget(self.val_summary)
        self.val_table = QtWidgets.QTableWidget(0, 2)
        self.val_table.setHorizontalHeaderLabels(["Item", "Value"])
        self.val_table.horizontalHeader().setStretchLastSection(True)
        self.val_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        vl.addWidget(self.val_table)
        self.fcff_block = QtWidgets.QLabel("")
        self.fcff_block.setWordWrap(True)
        self.fcff_block.setObjectName("kvKey")
        vl.addWidget(self.fcff_block)
        self.subtabs.addTab(val_w, "Valuation")

        root.addWidget(self.subtabs, 1)

        self.empty_lbl = QtWidgets.QLabel("Select a bank issuer to open the bank workspace.")
        self.empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_lbl.setObjectName("kvKey")
        root.addWidget(self.empty_lbl)

    def set_workspace(self, db_path: Path, workspace_dir: Path, *, sample_mode: bool) -> None:
        self._db_path = db_path
        self._workspace_dir = workspace_dir
        self._sample_mode = sample_mode

    def set_theme(self, theme_name: str) -> None:
        self._dark = theme_name == "dark"
        _ = tokens_for(theme_name)

    def select_issuer(self, issuer_id: str) -> None:
        self._issuer_id = issuer_id
        self._reload()

    def _reload(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        conn = connect(self._db_path, create=False)
        try:
            fixtures = _repo_fixtures_dir()
            self._bundle = build_bank_workspace(
                conn,
                self._issuer_id,
                sample_mode=self._sample_mode,
                fixtures_dir=fixtures,
            )
        except Exception as exc:  # noqa: BLE001
            self.warn_lbl.setText(f"Banking unavailable: {exc}")
            self._bundle = None
            return
        finally:
            conn.close()
        self._render()

    def _render(self) -> None:
        b = self._bundle
        if b is None:
            return
        self.empty_lbl.hide()
        self.title_lbl.setText(f"Banking — {b.issuer_name} ({b.issuer_code})")
        self.variant_lbl.setText(
            f"Variant: {b.institution_variant} · model: {b.model_type}"
            + (" · SAMPLE MODE" if b.sample_mode else "")
        )
        if not b.available:
            self.warn_lbl.setText(b.unavailable_reason)
            for val in self._kpi_cards.values():
                val.setText("N/A")
            self.evidence.setRowCount(0)
            return

        notes: list[str] = []
        seen: set[str] = set()
        for part in (
            "Partial bank fixture — not full statements" if b.partial_fixture else "",
            b.mapping_note,
        ):
            for sentence in part.replace("·", ".").split("."):
                s = sentence.strip(" .")
                if not s:
                    continue
                key = s.casefold()
                if key in seen:
                    continue
                seen.add(key)
                notes.append(s)
        self.warn_lbl.setText(". ".join(notes) + ("." if notes else ""))

        for kid, card in self._kpi_cards.items():
            m = b.kpis.get(kid)
            if m is None:
                card.setText("N/A")
                card.setToolTip("")
                continue
            if m.status is MetricStatus.NA or m.value is None:
                card.setText("N/A")
                tip_parts = [m.status.value, *m.warnings, m.definition]
                card.setToolTip("\n".join(p for p in tip_parts if p))
            else:
                card.setText(m.format_display())
                card.setToolTip(f"{m.status.value}\n{m.definition}\n{m.formula_text}")
            if m.value is not None and m.value < 0:
                card.setStyleSheet("color: #B94B50;")
            else:
                card.setStyleSheet("")

        self.evidence.setRowCount(0)
        for f in b.facts:
            row = self.evidence.rowCount()
            self.evidence.insertRow(row)
            vals = [
                f.raw_label,
                f.account_id,
                _fmt_dec(f.value),
                f.currency,
                f.period_end,
                f.source_note,
            ]
            for c, text in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(text)
                if c == 5 and len(text) > 48:
                    item.setText(text[:45] + "…")
                    item.setToolTip(text)
                self.evidence.setItem(row, c, item)

        car = b.kpis.get("BANK.CAR")
        self.capital_lbl.setText(
            "Capital: "
            + (
                f"{car.format_display()} ({car.status.value}). "
                "No hardcoded prudential threshold. Book equity is never a CAR proxy."
                if car
                else "CAR N/A"
            )
        )

    def _on_evidence_selected(self) -> None:
        b = self._bundle
        if b is None:
            return
        rows = (
            self.evidence.selectionModel().selectedRows() if self.evidence.selectionModel() else []
        )
        if not rows:
            return
        idx = rows[0].row()
        if idx < 0 or idx >= len(b.facts):
            return
        # Emit matching KPI if any
        acct = b.facts[idx].account_id
        for m in b.kpis.values():
            if any(op[0] == acct for op in m.operands):
                self.metric_selected.emit(m)
                break

    def _run_stress(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        conn = connect(self._db_path, create=False)
        try:
            self._stress = run_demo_stress_suite(conn, self._issuer_id, persist=True)
        finally:
            conn.close()
        self._render_stress()
        self.subtabs.setCurrentIndex(1)

    def _render_stress(self) -> None:
        s = self._stress
        if s is None:
            return
        rows = [
            ("Net interest income", "net_interest_income"),
            ("Fee income", "fee_income"),
            ("Operating expense", "operating_expense"),
            ("Impairment", "impairment_charge"),
            ("Pre-tax profit", "pre_tax_profit"),
            ("Tax", "tax"),
            ("Net income", "net_income"),
            ("Dividends", "dividends"),
            ("Closing equity", "closing_equity"),
            ("Deposits closing", "deposits_closing"),
            ("ROE (avg equity)", "roe_avg_equity"),
        ]
        self.stress_table.setRowCount(0)
        for label, attr in rows:
            r = self.stress_table.rowCount()
            self.stress_table.insertRow(r)
            self.stress_table.setItem(r, 0, QtWidgets.QTableWidgetItem(label))
            for c, case in enumerate(("Base", "Adverse", "Favorable"), start=1):
                result = s.cases.get(case)
                val = getattr(result, attr, None) if result else None
                if attr == "roe_avg_equity" and val is not None:
                    text = f"{(val * Decimal(100)):.2f}%"
                else:
                    text = _fmt_dec(val)
                item = QtWidgets.QTableWidgetItem(text)
                if case == "Adverse":
                    item.setForeground(QtCore.Qt.GlobalColor.darkRed)
                self.stress_table.setItem(r, c, item)
        base = s.cases.get("Base")
        self.stress_car.setText(
            f"Regulatory CAR forecast: {base.car_forecast_status if base else 'Unsupported'}. "
            f"{base.equity_proxy_note if base else ''}. "
            f"Not modeled: {', '.join(base.not_modeled[:3]) if base else ''}…"
        )

    def _run_valuation(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        conn = connect(self._db_path, create=False)
        try:
            self._valuation = run_demo_bank_valuation(conn, self._issuer_id, persist=True)
        finally:
            conn.close()
        self._render_valuation()
        self.subtabs.setCurrentIndex(3)

    def _render_valuation(self) -> None:
        v = self._valuation
        if v is None:
            return
        b = v.bundle
        self.val_summary.setText(
            f"Bank valuation · {b.ke_label} · status {b.status.value}. "
            "Demo uses labelled synthetic G018/G019 inputs."
        )
        self.fcff_block.setText(
            ("BLOCKED: " if not b.fcff_eligible else "Qualified override: ") + b.fcff_block_reason
        )
        rows = [
            ("DDM value / share (G018)", _fmt_dec(b.ddm.value_per_share if b.ddm else None, 6)),
            ("DDM status", b.ddm.status.value if b.ddm else "N/A"),
            ("Residual income value (G019)", _fmt_dec(b.ri.value if b.ri else None, 6)),
            ("RI status", b.ri.status.value if b.ri else "N/A"),
            ("Ke label", b.ke_label),
        ]
        self.val_table.setRowCount(0)
        for label, val in rows:
            r = self.val_table.rowCount()
            self.val_table.insertRow(r)
            self.val_table.setItem(r, 0, QtWidgets.QTableWidgetItem(label))
            self.val_table.setItem(r, 1, QtWidgets.QTableWidgetItem(val))

    def _save_report(self) -> None:
        if self._bundle is None or self._workspace_dir is None:
            return
        if self._stress is None:
            self._run_stress()
        if self._valuation is None:
            self._run_valuation()
        reports = self._workspace_dir / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        pdf_path = reports / f"{self._bundle.issuer_code}_bank_report.pdf"
        sha = write_bank_report_pdf(
            pdf_path,
            self._bundle,
            self._stress,
            self._valuation,
            title=f"Bank report — {self._bundle.issuer_name}",
        )
        # Companion CSV/XLSX trace
        rows = [
            ["section", "key", "value"],
            ["meta", "issuer", self._bundle.issuer_code],
            ["meta", "sha256", sha],
        ]
        for kid, m in self._bundle.kpis.items():
            rows.append(["kpi", kid, m.format_display()])
            rows.append(["kpi_status", kid, m.status.value])
        if self._stress:
            for case, result in self._stress.cases.items():
                rows.append(["stress", f"{case}.closing_equity", _fmt_dec(result.closing_equity)])
                rows.append(["stress", f"{case}.net_income", _fmt_dec(result.net_income)])
        import csv

        from openpyxl import Workbook

        csv_path = reports / f"{self._bundle.issuer_code}_bank_report_trace.csv"
        xlsx_path = reports / f"{self._bundle.issuer_code}_bank_report_trace.xlsx"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        wb = Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = "trace"
        for row in rows:
            ws.append(row)
        wb.save(xlsx_path)
        self.warn_lbl.setText(f"Saved bank report: {pdf_path.name} (sha256 {sha[:12]}…)")

    def _open_learn(self) -> None:
        if self._db_path is None:
            return
        for lesson_id in ("BANK.CAR", "BANK.NPL", "BANK.DDM", "BANK.RI", "BANK.STRESS"):
            conn = connect(self._db_path, create=False)
            try:
                dlg = AcademyLessonDialog(conn, lesson_id, live_result=None, parent=self)
                dlg.exec()
                return
            except Exception:  # noqa: BLE001, S112
                continue
            finally:
                conn.close()
