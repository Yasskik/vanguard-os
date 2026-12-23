"""Credit tab: dossier, schedule, coverage, scenarios, charts, memo — Private Bank look."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.credit import (
    CreditWorkspaceBundle,
    build_credit_workspace,
    export_credit_trace_csv,
    export_credit_trace_xlsx,
    memo_preview_text,
    persist_credit_run,
)
from vanguard.domain.engine.trace_adapters import coverage_trace, schedule_trace
from vanguard.infrastructure.backup import sha256_file
from vanguard.infrastructure.credit_pdf import write_credit_memo_pdf
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.export import new_report_directory, safe_report_stem
from vanguard.infrastructure.repositories import credit_repo
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.credit_charts import CreditChartsPanel
from vanguard.presentation.credit_dialogs import (
    AdjustmentDialog,
    CovenantDialog,
    CustomFactorDialog,
    DossierFacilityDialog,
    RatePathDialog,
    RefinanceDialog,
)
from vanguard.presentation.formula_inspector import bind_cell, enable_table_inspector
from vanguard.presentation.valuation import FlowLayout

METRIC_DISPLAY_NAMES: dict[str, str] = {
    "FS.CURRENT_RATIO": "Current ratio",
    "FS.QUICK_RATIO": "Quick ratio",
    "FS.DEBT_TO_EQUITY": "Debt / equity",
    "FS.LIAB_TO_EQUITY": "Liabilities / equity",
    "FS.NWC": "Net working capital",
    "FS.OPERATING_NWC": "Operating working capital",
    "FS.CASH_CONVERSION": "Cash conversion",
    "FS.ROA": "ROA",
    "FS.ROE": "ROE",
}


def _metric_name(metric_id: str) -> str:
    if metric_id in METRIC_DISPLAY_NAMES:
        return METRIC_DISPLAY_NAMES[metric_id]
    from vanguard.domain.engine.registry import FORMULA_REGISTRY

    entry = FORMULA_REGISTRY.get(metric_id)
    return entry.name_en if entry is not None else metric_id


def _fmt(x: Decimal | None, places: int = 2) -> str:
    if x is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(x.quantize(q), "f")


def _fmt_x(x: Decimal | None) -> str:
    """Display DSCR at 2 decimal places; exact value belongs in the tooltip."""
    if x is None:
        return "N/A"
    return f"{x.quantize(Decimal('0.01'))}x"


def _exact_tip(x: Decimal | None, display: str) -> str:
    if x is None:
        return "N/A — missing input"
    return f"Display: {display}\nExact: {format(x, 'f')}"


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
        self._custom_factor: Decimal | None = None
        self._dark = False
        self._loading_memo = False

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
        self.btn_favorable = QtWidgets.QPushButton("Favorable")
        self.btn_favorable.setObjectName("subtleBtn")
        self.btn_favorable.clicked.connect(lambda: self._set_case("Favorable"))
        actions.addWidget(self.btn_favorable)
        self.btn_custom = QtWidgets.QPushButton("Custom")
        self.btn_custom.setObjectName("subtleBtn")
        self.btn_custom.clicked.connect(self._set_custom)
        actions.addWidget(self.btn_custom)
        self.btn_edit = QtWidgets.QPushButton("Edit dossier / loan")
        self.btn_edit.setObjectName("subtleBtn")
        self.btn_edit.clicked.connect(self._edit_dossier)
        actions.addWidget(self.btn_edit)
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

        # --- Dossier ---
        dossier_page = QtWidgets.QWidget()
        dl = QtWidgets.QVBoxLayout(dossier_page)
        dl.setContentsMargins(0, 8, 0, 0)
        self.dossier_view = QtWidgets.QTextEdit()
        self.dossier_view.setReadOnly(True)
        dl.addWidget(self.dossier_view, 1)
        d_btns = FlowLayout(spacing=8)
        self.btn_add_adj = QtWidgets.QPushButton("Add adjustment")
        self.btn_add_adj.setObjectName("subtleBtn")
        self.btn_add_adj.clicked.connect(self._add_adjustment)
        d_btns.addWidget(self.btn_add_adj)
        self.btn_add_cov = QtWidgets.QPushButton("Add covenant")
        self.btn_add_cov.setObjectName("subtleBtn")
        self.btn_add_cov.clicked.connect(self._add_covenant)
        d_btns.addWidget(self.btn_add_cov)
        self.btn_rate_path = QtWidgets.QPushButton("Rate path")
        self.btn_rate_path.setObjectName("subtleBtn")
        self.btn_rate_path.clicked.connect(self._edit_rate_path)
        d_btns.addWidget(self.btn_rate_path)
        self.btn_refi = QtWidgets.QPushButton("Refinance")
        self.btn_refi.setObjectName("subtleBtn")
        self.btn_refi.clicked.connect(self._add_refinance)
        d_btns.addWidget(self.btn_refi)
        dl.addLayout(d_btns)

        # --- Schedule ---
        schedule_page = QtWidgets.QWidget()
        sl = QtWidgets.QVBoxLayout(schedule_page)
        sl.setContentsMargins(0, 8, 0, 0)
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
        sl.addWidget(self.schedule_table, 1)

        # --- Coverage ---
        coverage_page = QtWidgets.QWidget()
        cl = QtWidgets.QVBoxLayout(coverage_page)
        cl.setContentsMargins(0, 8, 0, 0)
        self.coverage_table = QtWidgets.QTableWidget(0, 6)
        self.coverage_table.setHorizontalHeaderLabels(
            ["Year", "CFADS unadj", "CFADS adj", "Debt service", "DSCR unadj", "DSCR adj"]
        )
        self.coverage_table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.coverage_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.coverage_table.setTextElideMode(Qt.TextElideMode.ElideNone)
        cl.addWidget(self.coverage_table, 1)

        # --- Metrics ---
        metrics_page = QtWidgets.QWidget()
        ml = QtWidgets.QVBoxLayout(metrics_page)
        ml.setContentsMargins(0, 8, 0, 0)
        self.metrics_view = QtWidgets.QTextEdit()
        self.metrics_view.setReadOnly(True)
        ml.addWidget(self.metrics_view, 1)

        # --- Charts ---
        charts_page = QtWidgets.QWidget()
        chl = QtWidgets.QVBoxLayout(charts_page)
        chl.setContentsMargins(0, 8, 0, 0)
        self.charts_panel = CreditChartsPanel()
        chl.addWidget(self.charts_panel, 1)

        # --- Scenarios ---
        scenarios_page = QtWidgets.QWidget()
        scl = QtWidgets.QVBoxLayout(scenarios_page)
        scl.setContentsMargins(0, 8, 0, 0)
        self.scenarios_view = QtWidgets.QTextEdit()
        self.scenarios_view.setReadOnly(True)
        scl.addWidget(self.scenarios_view, 1)

        # --- Memo ---
        memo_page = QtWidgets.QWidget()
        meml = QtWidgets.QVBoxLayout(memo_page)
        meml.setContentsMargins(0, 8, 0, 0)
        meml.addWidget(QtWidgets.QLabel("Owner verdict (free text — never auto approve/decline)"))
        self.memo_view = QtWidgets.QTextEdit()
        self.memo_view.setPlaceholderText("Owner verdict (free text — never auto approve/decline)")
        self.memo_view.setMaximumHeight(120)
        self.memo_view.textChanged.connect(self._on_verdict_changed)
        meml.addWidget(self.memo_view)
        save_verdict_row = QtWidgets.QHBoxLayout()
        self.btn_save_verdict = QtWidgets.QPushButton("Save verdict")
        self.btn_save_verdict.setObjectName("subtleBtn")
        self.btn_save_verdict.clicked.connect(self._persist_verdict)
        save_verdict_row.addWidget(self.btn_save_verdict)
        save_verdict_row.addStretch(1)
        meml.addLayout(save_verdict_row)
        meml.addWidget(QtWidgets.QLabel("Memo preview"))
        self.memo_preview = QtWidgets.QTextEdit()
        self.memo_preview.setReadOnly(True)
        meml.addWidget(self.memo_preview, 1)

        self.tabs.addTab(dossier_page, "Dossier")
        self.tabs.addTab(schedule_page, "Schedule")
        self.tabs.addTab(coverage_page, "Coverage")
        self.tabs.addTab(metrics_page, "Metrics")
        self.tabs.addTab(charts_page, "Charts")
        self.tabs.addTab(scenarios_page, "Scenarios")
        self.tabs.addTab(memo_page, "Memo")
        root.addWidget(self.tabs, 1)

        self.empty_lbl = QtWidgets.QLabel("No credit dossier yet")
        self.empty_lbl.setObjectName("kvKey")
        self.empty_lbl.setWordWrap(True)
        root.addWidget(self.empty_lbl)

    def set_theme(self, name: str) -> None:
        self._dark = name == "dark"
        self.charts_panel.set_theme(self._dark)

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

    def _set_custom(self) -> None:
        dlg = CustomFactorDialog(self, current=self._custom_factor)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        self._custom_factor = dlg.factor_value()
        self._case = "Custom"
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
                custom_cfads_factor=self._custom_factor if self._case == "Custom" else None,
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
            self._render_empty("No credit dossier yet — use Edit dossier / loan to create one")
            return
        self.empty_lbl.hide()
        self.tabs.show()
        self.badge_lbl.setText(b.lending_label.upper())
        sample = " · SAMPLE MODE" if b.sample_mode else ""
        self.warn_lbl.setText(f"Case: {self._case} · {b.adverse_note}{sample}")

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
                f"Balloon: {fac.balloon_text or 'N/A'}",
                f"Grace periods: {fac.grace_periods}",
                f"Source / rationale: {fac.source_or_rationale}",
            ]
        if b.fees:
            dossier_lines.append("")
            dossier_lines.append("Fees:")
            for fee in b.fees:
                dossier_lines.append(
                    f"  {fee['kind']}: amount={fee['amount_text'] or 'N/A'} "
                    f"source={fee['source'] or 'N/A'}"
                )
        if b.rate_path:
            dossier_lines.append("")
            dossier_lines.append("Variable-rate path:")
            for rp in b.rate_path:
                dossier_lines.append(
                    f"  P{rp['period_index']}: {rp['annual_rate_text']} ({rp['source'] or 'no source'})"
                )
        if b.adjustments:
            dossier_lines.append("")
            dossier_lines.append("CFADS adjustments:")
            for adj in b.adjustments:
                dossier_lines.append(
                    f"  {adj['period_label']}: {adj['amount_text']} — {adj['description']} "
                    f"[{adj['recurrence']}] src={adj['source']} / {adj['rationale']}"
                )
        if b.refinances:
            dossier_lines.append("")
            dossier_lines.append("Refinance scenarios (explicit only):")
            for rf in b.refinances:
                dossier_lines.append(
                    f"  {rf['refinance_date']}: repay {rf['repaid_amount_text'] or 'N/A'} "
                    f"fee={rf['fee_text'] or 'N/A'} — {rf['rationale']}"
                )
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
                exacts = [
                    None,
                    ln.opening,
                    ln.interest,
                    ln.principal,
                    ln.debt_service,
                    ln.closing,
                ]
                for j, v in enumerate(vals):
                    item = QtWidgets.QTableWidgetItem(v)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    if exacts[j] is not None:
                        item.setToolTip(_exact_tip(exacts[j], v))
                    if j:
                        field = ("", "opening", "interest", "principal", "debt_service", "closing")[
                            j
                        ]
                        bind_cell(
                            item,
                            schedule_trace(
                                b.schedule, ln, field, b.facility.currency if b.facility else ""
                            ),
                        )
                    self.schedule_table.setItem(i, j, item)

        enable_table_inspector(self.schedule_table, lambda: self._db_path)
        # Coverage — DSCR at 2 dp with exact tooltip
        self.coverage_table.setRowCount(len(b.coverage))
        for i, pc in enumerate(b.coverage):
            d_u = _fmt_x(pc.dscr.unadjusted_dscr)
            d_a = _fmt_x(pc.dscr.adjusted_dscr)
            vals = [
                pc.period_label,
                _fmt(pc.cfads.unadjusted),
                _fmt(pc.cfads.adjusted),
                _fmt(pc.debt_service),
                d_u,
                d_a,
            ]
            tips = [
                "",
                _exact_tip(pc.cfads.unadjusted, vals[1]),
                _exact_tip(pc.cfads.adjusted, vals[2]),
                _exact_tip(pc.debt_service, vals[3]),
                _exact_tip(pc.dscr.unadjusted_dscr, d_u),
                _exact_tip(pc.dscr.adjusted_dscr, d_a),
            ]
            for j, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if tips[j]:
                    item.setToolTip(tips[j])
                if j:
                    field = (
                        "",
                        "unadjusted",
                        "adjusted",
                        "debt_service",
                        "unadjusted_dscr",
                        "adjusted_dscr",
                    )[j]
                    bind_cell(item, coverage_trace(pc.cfads, pc.dscr, field))
                self.coverage_table.setItem(i, j, item)

        enable_table_inspector(self.coverage_table, lambda: self._db_path)
        # Borrower metrics
        self._render_metrics(b)

        # Charts
        self.charts_panel.set_theme(self._dark)
        self.charts_panel.set_charts(b.charts)

        # Scenarios
        scen = [
            f"Case: {self._case}",
            b.adverse_note or "Base case uses linked Level 04 forecast CFADS.",
            "",
        ]
        if self._case == "Custom" and self._custom_factor is not None:
            scen.append(f"Custom CFADS factor: {self._custom_factor}")
            scen.append("")
        scen.append("Covenants:")
        if not b.covenants:
            scen.append("  No covenant threshold entered")
        for c in b.covenants:
            scen.append(
                f"  {c.name}: {c.status} (actual {_fmt_x(c.actual)}, threshold {_fmt_x(c.threshold)})"
            )
            scen.append(f"    {c.note}")
        if b.refinances:
            scen.append("")
            scen.append("Refinances entered:")
            for rf in b.refinances:
                scen.append(f"  {rf['refinance_date']}: {rf['rationale']}")
        else:
            scen.append("")
            scen.append("No refinance entered — none assumed.")
        self.scenarios_view.setPlainText("\n".join(scen))

        # Memo verdict + preview
        self._loading_memo = True
        try:
            if self.memo_view.toPlainText().strip() == "":
                self.memo_view.setPlainText(b.dossier.owner_verdict)
        finally:
            self._loading_memo = False
        self.memo_preview.setPlainText(
            memo_preview_text(b, owner_verdict=self.memo_view.toPlainText())
        )

    def _render_metrics(self, b: CreditWorkspaceBundle) -> None:
        """Borrower metrics with readable names; internal ids stay in the tooltip."""
        bm = b.borrower_metrics
        if bm is None:
            self.metrics_view.setPlainText(
                "Borrower credit metrics unavailable (no Level 03 financials)."
            )
            self.metrics_view.setToolTip("")
            return
        lines = [
            f"Borrower credit metrics — latest period {bm.period_end or 'N/A'} ({bm.currency})",
            "Reused from Level 03 engine. Missing inputs show N/A.",
            "",
        ]
        tips: list[str] = []
        groups = (
            ("Liquidity", bm.liquidity),
            ("Leverage", bm.leverage),
            ("Working capital", bm.working_capital),
            ("Cash generation", bm.cash_generation),
        )
        for group, mapping in groups:
            lines.append(f"{group}:")
            if not mapping:
                lines.append("  N/A")
            for mid, m in mapping.items():
                lines.append(f"  {_metric_name(mid)}: {m.format_display()} [{m.status.value}]")
                tips.append(f"{_metric_name(mid)} = {mid}")
            lines.append("")
        ic = _fmt_x(bm.interest_cover) if bm.interest_cover is not None else "N/A"
        lines.append(f"Interest cover (EBIT / interest): {ic} [{bm.interest_cover_status}]")
        lines.append(f"  {bm.interest_cover_note}")
        if bm.interest_cover is not None:
            lines.append(f"  Exact: {format(bm.interest_cover, 'f')}")
        lines.append("")
        lines.append("Debt maturities (principal + balloon by year):")
        if not bm.debt_maturities:
            lines.append("  N/A — no schedule")
        for year, amt in bm.debt_maturities:
            lines.append(f"  {year}: {_fmt(amt)}")
        self.metrics_view.setPlainText("\n".join(lines))
        self.metrics_view.setToolTip("Metric ids (Level 03 engine):\n" + "\n".join(tips))

    def _on_verdict_changed(self) -> None:
        if self._loading_memo or self._bundle is None:
            return
        self.memo_preview.setPlainText(
            memo_preview_text(self._bundle, owner_verdict=self.memo_view.toPlainText())
        )

    def _persist_verdict(self) -> None:
        if self._db_path is None or self._bundle is None or self._bundle.dossier is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.set_owner_verdict(
                conn, self._bundle.dossier.id, self.memo_view.toPlainText()
            )
            conn.commit()
        finally:
            conn.close()
        self.warn_lbl.setText("Owner verdict saved on dossier")
        self.reload()

    def _edit_dossier(self) -> None:
        if self._db_path is None or self._issuer_id is None:
            return
        b = self._bundle
        dlg = DossierFacilityDialog(
            self,
            dossier=b.dossier if b else None,
            facility=b.facility if b else None,
        )
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        dpay = dlg.dossier_payload()
        fpay = dlg.facility_payload()
        conn = connect(self._db_path, create=False)
        try:
            if b is None or b.dossier is None:
                dossier = credit_repo.create_dossier(
                    conn,
                    issuer_id=self._issuer_id,
                    lending_label=dpay["lending_label"],
                    purpose=dpay["purpose"],
                    currency=dpay["currency"],
                    collateral_notes=dpay["collateral_notes"],
                    seniority=dpay["seniority"],
                    borrower_profile=dpay["borrower_profile"],
                    author="owner",
                )
                fac = credit_repo.create_facility(
                    conn,
                    dossier_id=dossier.id,
                    name=str(fpay["name"]),
                    principal_text=fpay["principal_text"]
                    if isinstance(fpay["principal_text"], str)
                    else None,
                    currency=str(fpay["currency"]),
                    draw_date=str(fpay["draw_date"]),
                    instalments=fpay["instalments"]
                    if isinstance(fpay["instalments"], int)
                    else None,
                    frequency=str(fpay["frequency"]),
                    rate_type=str(fpay["rate_type"]),
                    annual_rate_text=fpay["annual_rate_text"]
                    if isinstance(fpay["annual_rate_text"], str)
                    else None,
                    rate_basis=str(fpay["rate_basis"]),
                    amortization_type=str(fpay["amortization_type"]),
                    balloon_text=fpay["balloon_text"]
                    if isinstance(fpay["balloon_text"], str)
                    else None,
                    grace_periods=int(str(fpay["grace_periods"])),
                    rounding_mode=str(fpay["rounding_mode"]),
                    source_or_rationale=str(fpay["source_or_rationale"]),
                )
            else:
                credit_repo.update_dossier(
                    conn,
                    b.dossier.id,
                    lending_label=dpay["lending_label"],
                    purpose=dpay["purpose"],
                    currency=dpay["currency"],
                    collateral_notes=dpay["collateral_notes"],
                    seniority=dpay["seniority"],
                    borrower_profile=dpay["borrower_profile"],
                )
                if b.facility is None:
                    fac = credit_repo.create_facility(
                        conn,
                        dossier_id=b.dossier.id,
                        name=str(fpay["name"]),
                        principal_text=fpay["principal_text"]
                        if isinstance(fpay["principal_text"], str)
                        else None,
                        currency=str(fpay["currency"]),
                        draw_date=str(fpay["draw_date"]),
                        instalments=fpay["instalments"]
                        if isinstance(fpay["instalments"], int)
                        else None,
                        frequency=str(fpay["frequency"]),
                        rate_type=str(fpay["rate_type"]),
                        annual_rate_text=fpay["annual_rate_text"]
                        if isinstance(fpay["annual_rate_text"], str)
                        else None,
                        rate_basis=str(fpay["rate_basis"]),
                        amortization_type=str(fpay["amortization_type"]),
                        balloon_text=fpay["balloon_text"]
                        if isinstance(fpay["balloon_text"], str)
                        else None,
                        grace_periods=int(str(fpay["grace_periods"])),
                        rounding_mode=str(fpay["rounding_mode"]),
                        source_or_rationale=str(fpay["source_or_rationale"]),
                    )
                else:
                    fac = credit_repo.update_facility(
                        conn,
                        b.facility.id,
                        name=str(fpay["name"]),
                        principal_text=fpay["principal_text"]
                        if isinstance(fpay["principal_text"], str)
                        else None,
                        currency=str(fpay["currency"]),
                        draw_date=str(fpay["draw_date"]),
                        instalments=fpay["instalments"]
                        if isinstance(fpay["instalments"], int)
                        else None,
                        frequency=str(fpay["frequency"]),
                        rate_type=str(fpay["rate_type"]),
                        annual_rate_text=fpay["annual_rate_text"]
                        if isinstance(fpay["annual_rate_text"], str)
                        else None,
                        rate_basis=str(fpay["rate_basis"]),
                        amortization_type=str(fpay["amortization_type"]),
                        balloon_text=fpay["balloon_text"]
                        if isinstance(fpay["balloon_text"], str)
                        else None,
                        grace_periods=int(str(fpay["grace_periods"])),
                        rounding_mode=str(fpay["rounding_mode"]),
                        source_or_rationale=str(fpay["source_or_rationale"]),
                    )
            # Replace fee rows for periodic/upfront when provided
            for kind, key in (("periodic", "periodic_fee_text"), ("upfront", "upfront_fee_text")):
                text = fpay.get(key)
                if isinstance(text, str) and text:
                    # clear existing of this kind then add
                    for old in credit_repo.list_fees(conn, fac.id):
                        if old["kind"] == kind:
                            conn.execute("DELETE FROM credit_fee WHERE id = ?", (old["id"],))
                    credit_repo.add_fee(
                        conn,
                        facility_id=fac.id,
                        kind=kind,
                        amount_text=text,
                        source=str(fpay["source_or_rationale"]),
                    )
            conn.commit()
        except ValueError as exc:
            self.warn_lbl.setText(str(exc))
            return
        finally:
            conn.close()
        self.reload()

    def _add_adjustment(self) -> None:
        if self._db_path is None or self._bundle is None or self._bundle.dossier is None:
            return
        dlg = AdjustmentDialog(self)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        p = dlg.payload()
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.add_adjustment(
                conn,
                dossier_id=self._bundle.dossier.id,
                period_label=p["period_label"],
                amount_text=p["amount_text"],
                description=p["description"],
                source=p["source"],
                rationale=p["rationale"],
                recurrence=p["recurrence"],
                author="owner",
            )
            conn.commit()
        except ValueError as exc:
            self.warn_lbl.setText(str(exc))
        finally:
            conn.close()
        self.reload()

    def _add_covenant(self) -> None:
        if self._db_path is None or self._bundle is None or self._bundle.dossier is None:
            return
        dlg = CovenantDialog(self)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        p = dlg.payload()
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.add_covenant(
                conn,
                dossier_id=self._bundle.dossier.id,
                name=p["name"],
                metric=p["metric"],
                operator=p["operator"],
                threshold_text=p["threshold_text"],
                source=p["source"],
                source_date=p["source_date"],
            )
            conn.commit()
        except ValueError as exc:
            self.warn_lbl.setText(str(exc))
        finally:
            conn.close()
        self.reload()

    def _edit_rate_path(self) -> None:
        if self._db_path is None or self._bundle is None or self._bundle.facility is None:
            self.warn_lbl.setText("Create a facility before editing the rate path")
            return
        fac = self._bundle.facility
        n = fac.instalments or 4
        dlg = RatePathDialog(
            self,
            instalments=n,
            existing=list(self._bundle.rate_path),
        )
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.set_rate_path(conn, fac.id, dlg.entries())
            # Ensure rate_type is variable when a path is entered
            if dlg.entries() and fac.rate_type != "variable":
                credit_repo.update_facility(
                    conn,
                    fac.id,
                    name=fac.name,
                    principal_text=fac.principal_text,
                    currency=fac.currency,
                    draw_date=fac.draw_date,
                    instalments=fac.instalments,
                    frequency=fac.frequency,
                    rate_type="variable",
                    annual_rate_text=fac.annual_rate_text,
                    rate_basis=fac.rate_basis,
                    amortization_type=fac.amortization_type,
                    balloon_text=fac.balloon_text,
                    grace_periods=fac.grace_periods,
                    rounding_mode=fac.rounding_mode,
                    source_or_rationale=fac.source_or_rationale,
                )
            conn.commit()
        finally:
            conn.close()
        self.reload()

    def _add_refinance(self) -> None:
        if self._db_path is None or self._bundle is None or self._bundle.dossier is None:
            return
        if self._bundle.facility is None:
            self.warn_lbl.setText("Create a facility before entering a refinance")
            return
        dlg = RefinanceDialog(self, old_facility_id=self._bundle.facility.id)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        p = dlg.payload()
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.add_refinance(
                conn,
                dossier_id=self._bundle.dossier.id,
                old_facility_id=str(p["old_facility_id"]),
                refinance_date=str(p["refinance_date"]),
                repaid_amount_text=p["repaid_amount_text"]
                if isinstance(p["repaid_amount_text"], str)
                else None,
                fee_text=p["fee_text"] if isinstance(p["fee_text"], str) else None,
                rationale=str(p["rationale"]),
            )
            conn.commit()
        except ValueError as exc:
            self.warn_lbl.setText(str(exc))
        finally:
            conn.close()
        self.reload()

    def _save_memo(self) -> None:
        if self._bundle is None or self._workspace_dir is None or self._bundle.dossier is None:
            return
        if self._db_path is None:
            return
        # Persist verdict first
        verdict = self.memo_view.toPlainText()
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.set_owner_verdict(conn, self._bundle.dossier.id, verdict)
            conn.commit()
        finally:
            conn.close()
        # Reload so bundle carries verdict
        self.reload()
        if self._bundle is None or self._bundle.dossier is None:
            return
        reports = new_report_directory(self._workspace_dir, self._bundle.issuer_code + "_credit")
        pdf_path = reports / f"{safe_report_stem(self._bundle.issuer_code)}_credit_memo.pdf"
        csv_path = reports / f"{safe_report_stem(self._bundle.issuer_code)}_credit_memo.csv"
        xlsx_path = reports / f"{safe_report_stem(self._bundle.issuer_code)}_credit_memo.xlsx"
        digest = write_credit_memo_pdf(
            pdf_path,
            self._bundle,
            owner_verdict=verdict,
        )
        export_credit_trace_csv(csv_path, self._bundle)
        export_credit_trace_xlsx(xlsx_path, self._bundle)
        for artifact in (pdf_path, csv_path, xlsx_path):
            artifact.chmod(0o400)
        conn = connect(self._db_path, create=False)
        try:
            credit_repo.save_credit_snapshot(
                conn,
                dossier_id=self._bundle.dossier.id,
                lending_label=self._bundle.lending_label,
                run_id=None,
                assumptions={
                    "case": self._case,
                    "owner_verdict": verdict,
                    "artifact_hashes": {
                        "csv": sha256_file(csv_path),
                        "xlsx": sha256_file(xlsx_path),
                    },
                },
                as_of="",
                pdf_path=pdf_path.relative_to(self._workspace_dir).as_posix(),
                csv_path=csv_path.relative_to(self._workspace_dir).as_posix(),
                xlsx_path=xlsx_path.relative_to(self._workspace_dir).as_posix(),
                sha256=digest,
                model_version="1.0.0",
                registry_version="1.3.0",
            )
            conn.commit()
        finally:
            conn.close()
        self.warn_lbl.setText(
            f"Saved credit memo: {pdf_path.name} + CSV + XLSX (sha256 {digest[:12]}…)"
        )

    def _open_learn(self) -> None:
        if self._db_path is None:
            return
        menu = QtWidgets.QMenu(self)
        lessons = [
            ("CREDIT.CFADS", "CFADS"),
            ("CREDIT.DSCR", "DSCR"),
            ("CREDIT.SCHEDULE", "Loan schedule"),
        ]
        for mid, label in lessons:
            act = menu.addAction(label)
            act.setData(mid)
        chosen = menu.exec(self.btn_learn.mapToGlobal(self.btn_learn.rect().bottomLeft()))
        if chosen is None:
            return
        metric_id = str(chosen.data())
        conn = connect(self._db_path, create=False)
        try:
            dlg = AcademyLessonDialog(conn, metric_id, parent=self)
            dlg.exec()
        finally:
            conn.close()
