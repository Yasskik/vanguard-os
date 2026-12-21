"""Data Desk & Evidence Vault tab (Private Bank visual identity)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application import data_desk as data_desk_svc
from vanguard.application import evidence as evidence_svc
from vanguard.domain.amount import AmountError, ValueState
from vanguard.domain.facts import FactRecord, RevisionStatus
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.importers import ImportError_, StagedImport
from vanguard.infrastructure.repositories import companies_repo, data_desk_repo
from vanguard.infrastructure.vault import VaultError


def _status_badge_name(status: RevisionStatus) -> str:
    return {
        RevisionStatus.READY: "badgeReady",
        RevisionStatus.BLOCKED: "badgeBlocked",
        RevisionStatus.DRAFT: "badgeDraft",
        RevisionStatus.QUALIFIED: "badgeDraft",
        RevisionStatus.SUPERSEDED: "badgeSuperseded",
    }.get(status, "badgeDraft")


class DataDeskPage(QtWidgets.QWidget):
    fact_selected = QtCore.Signal(str)
    revision_context_changed = QtCore.Signal(str, str, str)  # period_label, currency, status
    data_changed = QtCore.Signal()

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._docs_dir: Path | None = None
        self._ws_dir: Path | None = None
        self._issuer_id: str | None = None
        self._facts: list[FactRecord] = []
        self._staged: StagedImport | None = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)

        # Top header
        hdr = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("Data Desk")
        title.setObjectName("sectionTitle")
        hdr.addWidget(title)
        hdr.addStretch(1)
        self.attach_btn = QtWidgets.QPushButton("Attach Source")
        self.attach_btn.setObjectName("subtleBtn")
        self.attach_btn.clicked.connect(self._attach_source_dialog)
        self.stage_btn = QtWidgets.QPushButton("Stage Import (CSV/XLSX)")
        self.stage_btn.setObjectName("primaryBtn")
        self.stage_btn.clicked.connect(self._stage_import_dialog)
        self.correct_btn = QtWidgets.QPushButton("Correct Revision")
        self.correct_btn.setObjectName("subtleBtn")
        self.correct_btn.clicked.connect(self._correct_revision_dialog)
        self.export_btn = QtWidgets.QPushButton("Export CSV")
        self.export_btn.setObjectName("subtleBtn")
        self.export_btn.clicked.connect(self._export_csv_dialog)
        for b in (self.attach_btn, self.stage_btn, self.correct_btn, self.export_btn):
            hdr.addWidget(b)
        root.addLayout(hdr)

        # Selector bar
        sel = QtWidgets.QHBoxLayout()
        sel.setSpacing(10)
        sel.addWidget(QtWidgets.QLabel("Issuer:"))
        self.issuer_combo = QtWidgets.QComboBox()
        self.issuer_combo.setMinimumWidth(210)
        self.issuer_combo.currentIndexChanged.connect(self._on_issuer_combo)
        sel.addWidget(self.issuer_combo)

        sel.addWidget(QtWidgets.QLabel("Revision:"))
        self.rev_combo = QtWidgets.QComboBox()
        self.rev_combo.setMinimumWidth(260)
        self.rev_combo.currentIndexChanged.connect(self._on_revision_changed)
        sel.addWidget(self.rev_combo, 1)

        self.rev_badge = QtWidgets.QLabel("NO REVISION")
        self.rev_badge.setObjectName("badgeSuperseded")
        sel.addWidget(self.rev_badge)
        root.addLayout(sel)

        # Staged Import Preview Card (hidden until a file is staged)
        self.stage_card = QtWidgets.QFrame()
        self.stage_card.setObjectName("cardFrame")
        self.stage_card.setVisible(False)
        stl = QtWidgets.QVBoxLayout(self.stage_card)
        stl.setContentsMargins(14, 12, 14, 12)
        stl.setSpacing(8)
        st_hdr = QtWidgets.QHBoxLayout()
        self.stage_title = QtWidgets.QLabel("Staged Import Preview")
        self.stage_title.setObjectName("sectionSubhead")
        st_hdr.addWidget(self.stage_title, 1)
        self.commit_stage_btn = QtWidgets.QPushButton("Commit Staged Import")
        self.commit_stage_btn.setObjectName("primaryBtn")
        self.commit_stage_btn.clicked.connect(self.commit_staged)
        self.cancel_stage_btn = QtWidgets.QPushButton("Cancel")
        self.cancel_stage_btn.setObjectName("subtleBtn")
        self.cancel_stage_btn.clicked.connect(self.cancel_staged)
        st_hdr.addWidget(self.commit_stage_btn)
        st_hdr.addWidget(self.cancel_stage_btn)
        stl.addLayout(st_hdr)

        self.stage_summary = QtWidgets.QLabel("")
        self.stage_summary.setWordWrap(True)
        stl.addWidget(self.stage_summary)

        self.stage_table = QtWidgets.QTableWidget(0, 7)
        self.stage_table.setHorizontalHeaderLabels(
            ["Row", "Period End", "Raw Label", "Mapped Account", "Value", "State", "Checks"]
        )
        self.stage_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.stage_table.verticalHeader().setVisible(False)
        shh = self.stage_table.horizontalHeader()
        for col in (0, 1, 3, 4, 5):
            shh.setSectionResizeMode(col, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        shh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        shh.setSectionResizeMode(6, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.stage_table.setMinimumHeight(130)
        self.stage_table.setMaximumHeight(175)
        stl.addWidget(self.stage_table)
        root.addWidget(self.stage_card)

        # Reconciliation strip
        self.recon_card = QtWidgets.QFrame()
        self.recon_card.setObjectName("cardFrame")
        rcl = QtWidgets.QVBoxLayout(self.recon_card)
        rcl.setContentsMargins(14, 10, 14, 10)
        rcl.setSpacing(6)
        rc_lbl = QtWidgets.QLabel("Reconciliation & Validation Checks (No Balancing Plugs)")
        rc_lbl.setObjectName("sectionSubhead")
        rcl.addWidget(rc_lbl)
        self.recon_table = QtWidgets.QTableWidget(0, 5)
        self.recon_table.setHorizontalHeaderLabels(
            ["Check", "Status", "Difference", "Tolerance", "Message"]
        )
        self.recon_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.recon_table.verticalHeader().setVisible(False)
        self.recon_table.horizontalHeader().setSectionResizeMode(
            4, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.recon_table.setMaximumHeight(130)
        rcl.addWidget(self.recon_table)
        root.addWidget(self.recon_card)

        # Main split: Statement Facts (top) + Evidence Vault (bottom)
        self.main_split = QtWidgets.QSplitter(Qt.Orientation.Vertical)
        self.main_split.setHandleWidth(6)

        facts_box = QtWidgets.QWidget()
        fl = QtWidgets.QVBoxLayout(facts_box)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(4)
        fl_hdr = QtWidgets.QLabel(
            "Committed Statement Facts (Click a row to inspect source provenance)"
        )
        fl_hdr.setObjectName("kvKey")
        fl.addWidget(fl_hdr)
        self.facts_table = QtWidgets.QTableWidget(0, 7)
        self.facts_table.setHorizontalHeaderLabels(
            ["Account", "Raw Label", "Value", "State", "Scale", "Currency", "Source Locator"]
        )
        self.facts_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.facts_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.facts_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.facts_table.verticalHeader().setVisible(False)
        self.facts_table.horizontalHeader().setSectionResizeMode(
            1, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.facts_table.horizontalHeader().setSectionResizeMode(
            6, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.facts_table.itemSelectionChanged.connect(self._on_fact_selected)
        fl.addWidget(self.facts_table)
        self.main_split.addWidget(facts_box)

        vault_box = QtWidgets.QWidget()
        vl = QtWidgets.QVBoxLayout(vault_box)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(4)
        vl_hdr = QtWidgets.QLabel("Evidence Vault (Immutable SHA-256 Originals)")
        vl_hdr.setObjectName("kvKey")
        vl.addWidget(vl_hdr)
        self.vault_table = QtWidgets.QTableWidget(0, 5)
        self.vault_table.setHorizontalHeaderLabels(
            ["Original Name", "Media Type", "Size (B)", "SHA-256", "Period / Note"]
        )
        self.vault_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.vault_table.verticalHeader().setVisible(False)
        self.vault_table.horizontalHeader().setSectionResizeMode(
            0, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.vault_table.horizontalHeader().setSectionResizeMode(
            4, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        vl.addWidget(self.vault_table)
        self.main_split.addWidget(vault_box)
        self.main_split.setSizes([270, 120])
        root.addWidget(self.main_split, 1)

    def set_workspace(self, db_path: Path, workspace_dir: Path, documents_dir: Path) -> None:
        self._db_path = db_path
        self._ws_dir = workspace_dir
        self._docs_dir = documents_dir
        self._staged = None
        self.stage_card.setVisible(False)
        self.refresh_issuers()

    def select_issuer(self, issuer_id: str) -> None:
        idx = self.issuer_combo.findData(issuer_id)
        if idx >= 0:
            self.issuer_combo.setCurrentIndex(idx)

    def refresh_issuers(self) -> None:
        if self._db_path is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            issuers = companies_repo.list_issuers(conn, include_archived=True)
        finally:
            conn.close()
        self.issuer_combo.blockSignals(True)
        prev = self._issuer_id
        self.issuer_combo.clear()
        for iss in issuers:
            self.issuer_combo.addItem(f"{iss.code or iss.id} — {iss.legal_name_en}", iss.id)
        idx = self.issuer_combo.findData(prev) if prev else 0
        if idx < 0 and self.issuer_combo.count() > 0:
            idx = 0
        if idx >= 0:
            self.issuer_combo.setCurrentIndex(idx)
            self._issuer_id = str(self.issuer_combo.currentData())
        else:
            self._issuer_id = None
        self.issuer_combo.blockSignals(False)
        self._reload_revisions_and_vault()

    def _on_issuer_combo(self) -> None:
        data = self.issuer_combo.currentData()
        self._issuer_id = str(data) if data else None
        self._reload_revisions_and_vault()

    def _reload_revisions_and_vault(self) -> None:
        if self._db_path is None or self._issuer_id is None:
            self.rev_combo.clear()
            self.facts_table.setRowCount(0)
            self.recon_table.setRowCount(0)
            self.vault_table.setRowCount(0)
            self.rev_badge.setText("NO REVISION")
            return

        conn = connect(self._db_path, create=False)
        try:
            revs = data_desk_repo.list_revisions(conn, self._issuer_id)
            periods = {p.id: p for p in data_desk_repo.list_periods(conn, self._issuer_id)}
            docs = data_desk_repo.list_source_documents(conn, issuer_id=self._issuer_id)
        finally:
            conn.close()

        self.rev_combo.blockSignals(True)
        self.rev_combo.clear()
        for rev in revs:
            per = periods.get(rev.period_id)
            plab = f"{per.period_end} ({per.period_type})" if per else rev.period_id
            self.rev_combo.addItem(f"{plab} · Rev {rev.revision_no} [{rev.status.value}]", rev.id)
        self.rev_combo.blockSignals(False)

        self.vault_table.setRowCount(len(docs))
        for r, d in enumerate(docs):
            vals = [
                d.original_name,
                d.media_type,
                str(d.size_bytes),
                d.sha256[:16] + "…",
                f"{d.period_label or ''} {d.source_note}".strip() or "—",
            ]
            for c, v in enumerate(vals):
                self.vault_table.setItem(r, c, QtWidgets.QTableWidgetItem(v))

        self._on_revision_changed()

    def _on_revision_changed(self) -> None:
        if self._db_path is None:
            return
        rev_id = self.rev_combo.currentData()
        if not rev_id:
            self.facts_table.setRowCount(0)
            self.recon_table.setRowCount(0)
            self.rev_badge.setText("NO REVISION")
            self.rev_badge.setObjectName("badgeSuperseded")
            self._repolish(self.rev_badge)
            return

        conn = connect(self._db_path, create=False)
        try:
            rev = data_desk_repo.get_revision(conn, str(rev_id))
            per = data_desk_repo.get_period(conn, rev.period_id)
            facts = data_desk_repo.list_facts(conn, rev.id)
            checks = data_desk_repo.list_validation_results(conn, rev.id)
        finally:
            conn.close()

        self.rev_badge.setText(rev.status.value.upper())
        self.rev_badge.setObjectName(_status_badge_name(rev.status))
        self._repolish(self.rev_badge)

        currency = facts[0].currency if facts else "—"
        self.revision_context_changed.emit(
            f"{per.period_end} (Rev {rev.revision_no})", currency, rev.status.value
        )

        self.recon_table.setRowCount(len(checks))
        for r, chk in enumerate(checks):
            vals = [
                chk.check_id,
                chk.status.value,
                format(chk.difference, "f") if chk.difference is not None else "—",
                format(chk.tolerance, "f"),
                chk.message,
            ]
            for c, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                if c in (0, 1, 2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.recon_table.setItem(r, c, item)

        self._facts = facts
        self.facts_table.blockSignals(True)
        self.facts_table.setRowCount(len(facts))
        for r, f in enumerate(facts):
            vals = [
                f.account_id or "(Unmapped)",
                f.raw_label,
                f.display_value,
                f.value_state.value,
                f"×{f.scale}",
                f.currency,
                f.source_locator or "—",
            ]
            for c, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                if c == 2:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                elif c in (3, 4, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.facts_table.setItem(r, c, item)
        self.facts_table.blockSignals(False)
        if facts:
            self.facts_table.selectRow(0)
            self.fact_selected.emit(facts[0].id)

    def _on_fact_selected(self) -> None:
        rows = self.facts_table.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if 0 <= idx < len(self._facts):
            self.fact_selected.emit(self._facts[idx].id)

    @staticmethod
    def _repolish(w: QtWidgets.QWidget) -> None:
        style = w.style()
        if style is not None:
            style.unpolish(w)
            style.polish(w)

    def stage_file(self, path: Path) -> StagedImport | None:
        if self._db_path is None:
            return None
        conn = connect(self._db_path, create=False)
        try:
            staged = data_desk_svc.stage_import_file(conn, path)
        except ImportError_ as exc:
            QtWidgets.QMessageBox.warning(self, "Import Rejected", str(exc))
            return None
        finally:
            conn.close()

        self._staged = staged
        self.stage_card.setVisible(True)
        self.stage_title.setText(
            f"Staged Import Preview — {staged.file_path.name} ({len(staged.rows)} rows)"
        )
        err_rows = sum(1 for r in staged.rows if r.errors)
        warn_rows = sum(1 for r in staged.rows if r.warnings)
        if staged.file_errors:
            self.stage_summary.setText("FILE ERRORS: " + "; ".join(staged.file_errors))
            self.commit_stage_btn.setEnabled(False)
        else:
            self.stage_summary.setText(
                f"Ready for user approval: {len(staged.rows)} rows · "
                f"{err_rows} error rows · {warn_rows} warning rows. "
                "Cancel discards staged data with zero database changes."
            )
            self.commit_stage_btn.setEnabled(True)

        self.stage_table.setRowCount(len(staged.rows))
        for r, row in enumerate(staged.rows):
            msg = "; ".join([f"ERR: {e}" for e in row.errors] + row.warnings) or "OK"
            vals = [
                str(row.row_number),
                row.period_end,
                row.raw_label,
                row.account_id or "(Unmapped)",
                row.value_text if row.value_text is not None else "Missing",
                row.value_state.value,
                msg,
            ]
            for c, v in enumerate(vals):
                self.stage_table.setItem(r, c, QtWidgets.QTableWidgetItem(v))
        return staged

    def commit_staged(self) -> None:
        if self._db_path is None or self._staged is None:
            return
        conn = connect(self._db_path)
        try:
            data_desk_svc.commit_staged_import(
                conn, self._staged, tolerance=Decimal("0.01"), reason="User-approved staged import"
            )
        except ImportError_ as exc:
            QtWidgets.QMessageBox.warning(self, "Commit Rejected", str(exc))
            return
        finally:
            conn.close()
        self._staged = None
        self.stage_card.setVisible(False)
        self._reload_revisions_and_vault()
        self.data_changed.emit()

    def cancel_staged(self) -> None:
        self._staged = None
        self.stage_card.setVisible(False)
        self.stage_table.setRowCount(0)

    def _attach_source_dialog(self) -> None:
        if self._db_path is None or self._docs_dir is None:
            return
        fname, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Attach Evidence Document",
            "",
            "Evidence (*.pdf *.xlsx *.csv *.md *.txt *.png *.jpg *.jpeg)",
        )
        if not fname:
            return
        conn = connect(self._db_path)
        try:
            evidence_svc.attach_document(
                conn, self._docs_dir, Path(fname), issuer_id=self._issuer_id
            )
        except VaultError as exc:
            QtWidgets.QMessageBox.warning(self, "Evidence Rejected", str(exc))
            return
        finally:
            conn.close()
        self._reload_revisions_and_vault()
        self.data_changed.emit()

    def _stage_import_dialog(self) -> None:
        fname, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Stage Statement Import", "", "Spreadsheets (*.csv *.xlsx)"
        )
        if fname:
            self.stage_file(Path(fname))

    def _correct_revision_dialog(self) -> None:
        if self._db_path is None:
            return
        rev_id = self.rev_combo.currentData()
        if not rev_id:
            return
        rows = self.facts_table.selectionModel().selectedRows()
        if not rows:
            QtWidgets.QMessageBox.information(
                self, "Select Fact", "Select a fact row in the table to correct."
            )
            return
        fact = self._facts[rows[0].row()]
        new_val, ok = QtWidgets.QInputDialog.getText(
            self,
            "Material Correction",
            f"New value for {fact.account_id or fact.raw_label} (type 'Missing' for missing):",
            text=fact.display_value,
        )
        if not ok:
            return
        reason, ok2 = QtWidgets.QInputDialog.getText(
            self, "Correction Reason (Required)", "Reason for creating a new revision:"
        )
        if not ok2 or not reason.strip():
            return
        state = ValueState.MISSING if new_val.strip().lower() == "missing" else ValueState.VERIFIED
        val_arg = None if state is ValueState.MISSING else new_val.strip()
        conn = connect(self._db_path)
        try:
            data_desk_svc.create_correction_revision(
                conn,
                original_revision_id=str(rev_id),
                reason=reason.strip(),
                corrections={fact.id: (val_arg, state)},
                tolerance=Decimal("0.01"),
            )
        except (ValueError, AmountError) as exc:
            QtWidgets.QMessageBox.warning(self, "Correction Rejected", str(exc))
            return
        finally:
            conn.close()
        self._reload_revisions_and_vault()
        self.data_changed.emit()

    def _export_csv_dialog(self) -> None:
        if self._db_path is None:
            return
        rev_id = self.rev_combo.currentData()
        if not rev_id:
            return
        fname, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export Mapped Facts with Sources", "vanguard_facts_export.csv", "CSV (*.csv)"
        )
        if not fname:
            return
        conn = connect(self._db_path, create=False)
        try:
            data_desk_svc.export_revision_csv(conn, str(rev_id), Path(fname))
        finally:
            conn.close()
