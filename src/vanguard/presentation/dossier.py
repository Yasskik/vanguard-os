"""First Research Dossier dialog opened from the Financials tab."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from vanguard.application.dossier import (
    ALLOWED_VIEW_LABELS,
    export_dossier_snapshot,
    has_newer_revisions,
    save_draft_dossier,
    verify_dossier_snapshot,
)
from vanguard.application.financials import FinancialsView
from vanguard.infrastructure.repositories.analysis_repo import (
    DossierVersionRecord,
    list_dossier_versions,
    list_dossiers,
)
from vanguard.presentation.formula_inspector import inspect_snapshot


class DossierDialog(QDialog):
    """Research Dossier composer & immutable A4 PDF snapshot manager."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        workspace_dir: Path,
        view: FinancialsView,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn = conn
        self._workspace_dir = workspace_dir
        self._view = view
        self._current_dossier_id: str | None = None
        self._versions_cache: list[DossierVersionRecord] = []

        self.setWindowTitle(
            f"Research Dossier · {view.issuer.legal_name_en} ({(view.issuer.code or view.issuer.id)})"
        )
        self.resize(1040, 680)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Header banner
        hdr = QHBoxLayout()
        h_lbl = QLabel(
            f"Research Dossier — {view.issuer.legal_name_en} ({(view.issuer.code or view.issuer.id)})"
        )
        h_lbl.setProperty("heading", True)
        hdr.addWidget(h_lbl, 1)
        demo_tag = (
            "SAMPLE MODE · "
            if bool(
                (view.issuer.code or view.issuer.id)
                and "DEMO" in (view.issuer.code or view.issuer.id).upper()
            )
            else ""
        )
        rev_lbl = QLabel(
            f"{demo_tag}Basis: {view.mode.title()} · Revisions: {', '.join(view.revision_ids)}"
        )
        rev_lbl.setProperty("muted", True)
        hdr.addWidget(rev_lbl)
        root.addLayout(hdr)

        splitter = QSplitter()

        # Left pane: Dossier form
        left = QFrame()
        left.setProperty("card", True)
        lf = QVBoxLayout(left)
        lf.setContentsMargins(16, 14, 16, 14)
        lf.setSpacing(10)

        form = QFormLayout()
        self.title_edit = QLineEdit(f"{view.issuer.legal_name_en} — Historical Financial Dossier")
        self.author_edit = QLineEdit("Yamen Agha")
        self.date_edit = QLineEdit(datetime.now(UTC).strftime("%Y-%m-%d"))
        self.view_combo = QComboBox()
        self.view_combo.addItems(list(ALLOWED_VIEW_LABELS))
        self.view_combo.setCurrentText("No view")

        form.addRow("Dossier Title:", self.title_edit)
        form.addRow("Author:", self.author_edit)
        form.addRow("Coverage Date:", self.date_edit)
        form.addRow("Owner View:", self.view_combo)
        lf.addLayout(form)

        lf.addWidget(QLabel("Executive Thesis (owner-authored):"))
        self.thesis_edit = QPlainTextEdit()
        self.thesis_edit.setPlaceholderText(
            "Summarize revenue trajectory, margin discipline, cash conversion, and balance-sheet strength..."
        )
        self.thesis_edit.setPlainText(
            f"{view.issuer.legal_name_en} demonstrates consistent top-line expansion across "
            f"{', '.join(view.period_ends)} with positive operating cash flow and verified balance-sheet liquidity."
        )
        lf.addWidget(self.thesis_edit, 1)

        lf.addWidget(QLabel("Limitations, Warnings & Data Quality:"))
        self.limits_edit = QPlainTextEdit()
        default_limits = (
            "Synthetic demonstration data; not investment advice. "
            if bool(
                (view.issuer.code or view.issuer.id)
                and "DEMO" in (view.issuer.code or view.issuer.id).upper()
            )
            else "Historical figures only; review source filings before drawing forward conclusions. "
        )
        if view.stale:
            default_limits += "Upstream statement revision has stale markers requiring review."
        self.limits_edit.setPlainText(default_limits)
        self.limits_edit.setMaximumHeight(90)
        lf.addWidget(self.limits_edit)

        lf.addWidget(QLabel("Owner Conclusion (app never auto-generates Buy/Sell):"))
        self.conclusion_edit = QPlainTextEdit()
        self.conclusion_edit.setPlainText(
            "Owner maintains a neutral analytical stance ('No view') pending additional operating disclosures."
        )
        self.conclusion_edit.setMaximumHeight(90)
        lf.addWidget(self.conclusion_edit)

        btns = QHBoxLayout()
        self.btn_draft = QPushButton("Save Draft")
        self.btn_draft.clicked.connect(self._save_draft)
        btns.addWidget(self.btn_draft)

        self.btn_export = QPushButton("Export Immutable A4 PDF + CSV/XLSX")
        self.btn_export.setProperty("primary", True)
        self.btn_export.clicked.connect(self._export_snapshot)
        btns.addWidget(self.btn_export)
        lf.addLayout(btns)

        self.status_lbl = QLabel("Ready — Owner View defaults to 'No view'.")
        self.status_lbl.setProperty("muted", True)
        lf.addWidget(self.status_lbl)

        # Right pane: Immutable snapshot history
        right = QFrame()
        right.setProperty("card", True)
        rf = QVBoxLayout(right)
        rf.setContentsMargins(14, 14, 14, 14)
        rf.setSpacing(8)

        rh = QLabel("Dossier Versions & Immutable Snapshots")
        rh.setProperty("subheading", True)
        rf.addWidget(rh)

        self.ver_list = QListWidget()
        self.ver_list.currentRowChanged.connect(self._on_version_selected)
        rf.addWidget(self.ver_list, 1)

        self.ver_detail = QLabel("Select a version to inspect hash and revision status.")
        self.ver_detail.setWordWrap(True)
        self.ver_detail.setProperty("mono", True)
        rf.addWidget(self.ver_detail)

        v_acts = QHBoxLayout()
        self.btn_verify = QPushButton("Verify SHA-256")
        self.btn_verify.clicked.connect(self._verify_selected)
        v_acts.addWidget(self.btn_verify)

        self.btn_open_pdf = QPushButton("Open PDF")
        self.btn_open_pdf.clicked.connect(self._open_selected_pdf)
        v_acts.addWidget(self.btn_open_pdf)
        rf.addLayout(v_acts)
        inspect_btn = QPushButton("ⓘ Saved calculation traces")
        inspect_btn.clicked.connect(self._inspect_saved_traces)
        rf.addWidget(inspect_btn)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([660, 360])
        root.addWidget(splitter, 1)

        self._reload_history()

    def _reload_history(self) -> None:
        self.ver_list.clear()
        self._versions_cache = []
        dossiers = list_dossiers(self._conn, self._view.issuer.id)
        if dossiers:
            self._current_dossier_id = dossiers[0].id
            for d in dossiers:
                for v in list_dossier_versions(self._conn, d.id):
                    self._versions_cache.append(v)
                    newer = has_newer_revisions(self._conn, self._view.issuer.id, v)
                    tag = "SNAPSHOT" if v.pdf_path else "DRAFT"
                    warn = " [Newer revision available]" if newer else ""
                    item = QListWidgetItem(
                        f"v{v.version_no} · {tag} · {v.coverage_date} · View: {v.view_label}{warn}"
                    )
                    self.ver_list.addItem(item)

    def _save_draft(self) -> None:
        dos, ver = save_draft_dossier(
            self._conn,
            view=self._view,
            title=self.title_edit.text().strip() or "Untitled Dossier",
            author=self.author_edit.text().strip(),
            coverage_date=self.date_edit.text().strip(),
            thesis=self.thesis_edit.toPlainText(),
            limitations=self.limits_edit.toPlainText(),
            conclusion=self.conclusion_edit.toPlainText(),
            view_label=self.view_combo.currentText(),
            dossier_id=self._current_dossier_id,
        )
        self._current_dossier_id = dos.id
        self.status_lbl.setText(f"Saved Draft v{ver.version_no} ({ver.created_at}).")
        self._reload_history()

    def _export_snapshot(self) -> None:
        bundle = export_dossier_snapshot(
            self._conn,
            workspace_dir=self._workspace_dir,
            view=self._view,
            title=self.title_edit.text().strip() or "Untitled Dossier",
            author=self.author_edit.text().strip(),
            coverage_date=self.date_edit.text().strip(),
            thesis=self.thesis_edit.toPlainText(),
            limitations=self.limits_edit.toPlainText(),
            conclusion=self.conclusion_edit.toPlainText(),
            view_label=self.view_combo.currentText(),
            dossier_id=self._current_dossier_id,
        )
        self._current_dossier_id = bundle.dossier.id
        self.status_lbl.setText(
            f"Exported immutable Snapshot v{bundle.version.version_no}: {bundle.pdf_path.name} "
            f"(SHA-256 {bundle.pdf_sha256[:12]}...) + companion CSV & XLSX."
        )
        self._reload_history()

    def _on_version_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._versions_cache):
            return
        v = self._versions_cache[row]
        newer = has_newer_revisions(self._conn, self._view.issuer.id, v)
        lines = [
            f"Version: v{v.version_no} ({'Snapshot' if v.pdf_path else 'Draft'})",
            f"Created: {v.created_at}",
            f"Owner View: {v.view_label}",
            f"Revisions: {', '.join(v.revision_ids)}",
            f"PDF: {v.pdf_path or '—'}",
            f"SHA-256: {v.pdf_sha256[:24] + '...' if v.pdf_sha256 else '—'}",
        ]
        if newer:
            lines.append("NOTICE: Newer upstream statement revision available.")
        self.ver_detail.setText("\n".join(lines))

    def _inspect_saved_traces(self) -> None:
        row = self.ver_list.currentRow()
        if 0 <= row < len(self._versions_cache):
            v = self._versions_cache[row]
            manifest = json.loads(v.manifest_json) if v.manifest_json else {}
            inspect_snapshot(
                self, self._conn, "dossier", v.id, manifest.get("formula_trace_digests")
            )

    def _verify_selected(self) -> None:
        row = self.ver_list.currentRow()
        if row < 0 or row >= len(self._versions_cache):
            return
        ok, msg = verify_dossier_snapshot(self._workspace_dir, self._versions_cache[row])
        if ok:
            QMessageBox.information(self, "Snapshot Verification", msg)
        else:
            QMessageBox.warning(self, "Snapshot Verification", msg)

    def _open_selected_pdf(self) -> None:
        row = self.ver_list.currentRow()
        if row < 0 or row >= len(self._versions_cache):
            return
        v = self._versions_cache[row]
        if not v.pdf_path:
            QMessageBox.information(
                self, "Draft Version", "Export a Snapshot first to generate an A4 PDF."
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._workspace_dir / v.pdf_path)))
