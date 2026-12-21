"""Companies & Securities tab (Private Bank visual identity)."""

from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from vanguard.application import companies as companies_svc
from vanguard.domain.entities import EntityError, Issuer
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.repositories import companies_repo, data_desk_repo


class _NewCompanyDialog(QtWidgets.QDialog):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Company / Issuer")
        self.setMinimumWidth(420)
        form = QtWidgets.QFormLayout(self)
        self.code = QtWidgets.QLineEdit()
        self.code.setPlaceholderText("e.g. SYNTH-01")
        self.name_en = QtWidgets.QLineEdit()
        self.name_ar = QtWidgets.QLineEdit()
        self.sector = QtWidgets.QLineEdit("Manufacturing")
        self.model_type = QtWidgets.QComboBox()
        self.model_type.addItems(["corporate", "bank", "insurance", "holding"])
        self.currency = QtWidgets.QLineEdit("USD")
        self.fy_end = QtWidgets.QLineEdit("12-31")
        self.exchange = QtWidgets.QLineEdit("DEMO")
        self.ticker = QtWidgets.QLineEdit()
        self.eff_from = QtWidgets.QLineEdit("2024-01-01")
        form.addRow("Code *", self.code)
        form.addRow("Legal Name (EN) *", self.name_en)
        form.addRow("Legal Name (AR)", self.name_ar)
        form.addRow("Sector", self.sector)
        form.addRow("Model Type", self.model_type)
        form.addRow("Currency", self.currency)
        form.addRow("Fiscal Year End", self.fy_end)
        form.addRow("Initial Exchange", self.exchange)
        form.addRow("Initial Ticker", self.ticker)
        form.addRow("Effective From", self.eff_from)

        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)


class CompaniesPage(QtWidgets.QWidget):
    issuer_selected = QtCore.Signal(str)
    universe_changed = QtCore.Signal()

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._selected_id: str | None = None
        self._issuers: list[Issuer] = []

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)

        # Header + toolbar
        hdr = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("Companies")
        title.setObjectName("sectionTitle")
        hdr.addWidget(title)
        hdr.addStretch(1)
        self.new_btn = QtWidgets.QPushButton("+ New Company")
        self.new_btn.setObjectName("primaryBtn")
        self.new_btn.clicked.connect(self._create_company)
        hdr.addWidget(self.new_btn)
        root.addLayout(hdr)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(8)
        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText(
            "Filter by code, English/Arabic name, alias, or ticker…"
        )
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh)
        self.sector_combo = QtWidgets.QComboBox()
        self.sector_combo.addItem("All sectors", "")
        self.sector_combo.currentIndexChanged.connect(self.refresh)
        self.watchlist_chk = QtWidgets.QCheckBox("Watchlist only")
        self.watchlist_chk.toggled.connect(self.refresh)
        self.archived_chk = QtWidgets.QCheckBox("Show archived")
        self.archived_chk.toggled.connect(self.refresh)
        bar.addWidget(self.search_input, 2)
        bar.addWidget(self.sector_combo)
        bar.addWidget(self.watchlist_chk)
        bar.addWidget(self.archived_chk)
        root.addLayout(bar)

        # Main split: table (top/left) + detail card (bottom/right)
        self.split = QtWidgets.QSplitter(Qt.Orientation.Vertical)
        self.split.setHandleWidth(6)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Code", "Legal Name (EN)", "Arabic Name", "Ticker", "Sector", "Currency", "Watch"]
        )
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setStretchLastSection(False)
        for col in (0, 3, 4, 5, 6):
            hh.setSectionResizeMode(col, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.split.addWidget(self.table)

        # Detail card
        self.detail_card = QtWidgets.QFrame()
        self.detail_card.setObjectName("cardFrame")
        dl = QtWidgets.QVBoxLayout(self.detail_card)
        dl.setContentsMargins(16, 14, 16, 14)
        dl.setSpacing(10)

        self.det_title = QtWidgets.QLabel("Select a company to inspect profile & ticker history")
        self.det_title.setObjectName("sectionSubhead")
        self.det_title.setWordWrap(True)
        dl.addWidget(self.det_title)
        act_row = QtWidgets.QHBoxLayout()
        act_row.setSpacing(6)
        self.wl_btn = QtWidgets.QPushButton("Toggle Watchlist")
        self.wl_btn.setObjectName("subtleBtn")
        self.wl_btn.clicked.connect(self._toggle_watchlist)
        self.alias_btn = QtWidgets.QPushButton("+ Alias")
        self.alias_btn.setObjectName("subtleBtn")
        self.alias_btn.clicked.connect(self._add_alias)
        self.rename_btn = QtWidgets.QPushButton("Rename Ticker")
        self.rename_btn.setObjectName("subtleBtn")
        self.rename_btn.clicked.connect(self._rename_ticker)
        self.archive_btn = QtWidgets.QPushButton("Archive")
        self.archive_btn.setObjectName("subtleBtn")
        self.archive_btn.clicked.connect(self._toggle_archive)
        for b in (self.wl_btn, self.alias_btn, self.rename_btn, self.archive_btn):
            b.setEnabled(False)
            act_row.addWidget(b)
        act_row.addStretch(1)
        dl.addLayout(act_row)

        self.det_meta = QtWidgets.QLabel("")
        self.det_meta.setObjectName("muted")
        self.det_meta.setWordWrap(True)
        dl.addWidget(self.det_meta)

        self.det_aliases = QtWidgets.QLabel("")
        self.det_aliases.setWordWrap(True)
        dl.addWidget(self.det_aliases)

        hist_lbl = QtWidgets.QLabel("Securities & Effective Ticker History")
        hist_lbl.setObjectName("kvKey")
        dl.addWidget(hist_lbl)

        self.ticker_table = QtWidgets.QTableWidget(0, 5)
        self.ticker_table.setHorizontalHeaderLabels(
            ["Security ID", "Share Class", "Exchange : Ticker", "Effective From", "Effective To"]
        )
        self.ticker_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ticker_table.verticalHeader().setVisible(False)
        self.ticker_table.horizontalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        self.ticker_table.setMinimumHeight(96)
        dl.addWidget(self.ticker_table)

        self.split.addWidget(self.detail_card)
        self.split.setSizes([260, 260])
        root.addWidget(self.split, 1)

    def set_database(self, db_path: Path) -> None:
        self._db_path = db_path
        self._selected_id = None
        self._reload_sectors()
        self.refresh()

    def select_issuer(self, issuer_id: str) -> None:
        self._selected_id = issuer_id
        for row_idx, iss in enumerate(self._issuers):
            if iss.id == issuer_id:
                self.table.selectRow(row_idx)
                break
        self._render_detail()

    def _reload_sectors(self) -> None:
        if self._db_path is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            sectors = sorted(
                {i.sector for i in companies_repo.list_issuers(conn, include_archived=True)}
            )
        finally:
            conn.close()
        self.sector_combo.blockSignals(True)
        cur = self.sector_combo.currentData()
        self.sector_combo.clear()
        self.sector_combo.addItem("All sectors", "")
        for s in sectors:
            self.sector_combo.addItem(s, s)
        idx = self.sector_combo.findData(cur)
        if idx >= 0:
            self.sector_combo.setCurrentIndex(idx)
        self.sector_combo.blockSignals(False)

    def refresh(self) -> None:
        if self._db_path is None:
            return
        q = self.search_input.text().strip()
        sec_filter = str(self.sector_combo.currentData() or "")
        wl_only = self.watchlist_chk.isChecked()
        inc_arch = self.archived_chk.isChecked()

        conn = connect(self._db_path, create=False)
        try:
            issuers = (
                companies_repo.search_issuers(conn, q, include_archived=inc_arch)
                if q
                else companies_repo.list_issuers(
                    conn,
                    include_archived=inc_arch,
                    sector=sec_filter or None,
                    watchlist_only=wl_only,
                )
            )
            wl_ids = companies_repo.list_watchlist_issuer_ids(conn)
            if q and sec_filter:
                issuers = [i for i in issuers if i.sector == sec_filter]
            if q and wl_only:
                issuers = [i for i in issuers if i.id in wl_ids]

            tickers = {i.id: companies_repo.active_ticker_for_issuer(conn, i.id) for i in issuers}
        finally:
            conn.close()

        self._issuers = issuers
        self.table.blockSignals(True)
        self.table.setRowCount(len(issuers))
        sel_row = -1
        for r, iss in enumerate(issuers):
            vals = [
                (iss.code or iss.id) + (" [Archived]" if iss.is_archived else ""),
                iss.legal_name_en,
                iss.legal_name_ar or "—",
                tickers.get(iss.id, "—"),
                iss.sector,
                iss.reporting_currency,
                "★" if iss.id in wl_ids else "—",
            ]
            for c, txt in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(txt)
                if c in (0, 3, 5, 6):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r, c, item)
            if iss.id == self._selected_id:
                sel_row = r
        self.table.blockSignals(False)
        if sel_row >= 0:
            self.table.selectRow(sel_row)
        elif issuers and self._selected_id is None:
            self._selected_id = issuers[0].id
            self.table.selectRow(0)
        self._render_detail()

    def _on_row_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if 0 <= idx < len(self._issuers):
            self._selected_id = self._issuers[idx].id
            self._render_detail()
            self.issuer_selected.emit(self._selected_id)

    def _render_detail(self) -> None:
        if self._db_path is None or self._selected_id is None:
            self.det_title.setText("No company selected")
            self.det_meta.setText("Create a company or switch to the Demo workspace.")
            self.det_aliases.setText("")
            self.ticker_table.setRowCount(0)
            for b in (self.wl_btn, self.alias_btn, self.rename_btn, self.archive_btn):
                b.setEnabled(False)
            return

        conn = connect(self._db_path, create=False)
        try:
            summary = companies_svc.get_company_summary(conn, self._selected_id)
            docs = data_desk_repo.list_source_documents(conn, issuer_id=self._selected_id)
        except EntityError:
            self._selected_id = None
            return
        finally:
            conn.close()

        iss = summary.issuer
        self.det_title.setText(
            f"{iss.code or iss.id} — {iss.legal_name_en}"
            + (f"  |  {iss.legal_name_ar}" if iss.legal_name_ar else "")
        )
        self.det_meta.setText(
            f"Sector: {iss.sector}  ·  Model: {iss.model_type}  ·  "
            f"FY End: {iss.fiscal_year_end}  ·  Currency: {iss.reporting_currency}  ·  "
            f"Basis: {iss.accounting_basis}  ·  Vault Sources: {len(docs)}"
        )
        alias_str = ", ".join(f"{a.alias} ({a.language})" for a in summary.aliases) or "None"
        self.det_aliases.setText(f"Aliases: {alias_str}")

        self.wl_btn.setText("★ Watchlisted" if summary.watchlisted else "☆ Add Watchlist")
        self.archive_btn.setText("Restore" if iss.is_archived else "Archive")
        for b in (self.wl_btn, self.alias_btn, self.rename_btn, self.archive_btn):
            b.setEnabled(True)

        rows: list[tuple[str, str, str, str, str]] = []
        for sec, idents in summary.securities:
            if not idents:
                rows.append((sec.id, sec.share_class, "—", "—", "—"))
            for ident in idents:
                rows.append(
                    (
                        sec.id,
                        sec.share_class,
                        f"{ident.exchange}:{ident.ticker}",
                        ident.effective_from,
                        ident.effective_to or "Active",
                    )
                )
        self.ticker_table.setRowCount(len(rows))
        for r, vals in enumerate(rows):
            for c, v in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.ticker_table.setItem(r, c, item)

    def _create_company(self) -> None:
        if self._db_path is None:
            return
        dlg = _NewCompanyDialog(self)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return
        conn = connect(self._db_path)
        try:
            iss = companies_svc.create_company(
                conn,
                code=dlg.code.text(),
                name_en=dlg.name_en.text(),
                name_ar=dlg.name_ar.text(),
                sector=dlg.sector.text(),
                model_type=dlg.model_type.currentText(),
                fiscal_year_end=dlg.fy_end.text(),
                default_currency=dlg.currency.text(),
                initial_exchange=dlg.exchange.text().strip() or None,
                initial_ticker=dlg.ticker.text().strip() or None,
                effective_from=dlg.eff_from.text().strip() or "2024-01-01",
            )
            self._selected_id = iss.id
        except EntityError as exc:
            QtWidgets.QMessageBox.warning(self, "Cannot Create Company", str(exc))
            return
        finally:
            conn.close()
        self._reload_sectors()
        self.refresh()
        self.universe_changed.emit()

    def _toggle_watchlist(self) -> None:
        if self._db_path is None or self._selected_id is None:
            return
        conn = connect(self._db_path)
        try:
            cur = companies_repo.is_watchlisted(conn, self._selected_id)
            companies_repo.set_watchlist(conn, self._selected_id, watched=not cur)
        finally:
            conn.close()
        self.refresh()
        self.universe_changed.emit()

    def _add_alias(self) -> None:
        if self._db_path is None or self._selected_id is None:
            return
        alias, ok = QtWidgets.QInputDialog.getText(
            self, "Add Issuer Alias", "Alias (English or Arabic):"
        )
        if not ok or not alias.strip():
            return
        lang = "ar" if any("\u0600" <= ch <= "\u06ff" for ch in alias) else "en"
        conn = connect(self._db_path)
        try:
            companies_repo.add_alias(conn, self._selected_id, alias.strip(), language=lang)
        except EntityError as exc:
            QtWidgets.QMessageBox.warning(self, "Alias Error", str(exc))
            return
        finally:
            conn.close()
        self._render_detail()

    def _rename_ticker(self) -> None:
        if self._db_path is None or self._selected_id is None:
            return
        new_tk, ok = QtWidgets.QInputDialog.getText(
            self, "Rename Ticker", "New ticker symbol (closes current active interval):"
        )
        if not ok or not new_tk.strip():
            return
        eff, ok2 = QtWidgets.QInputDialog.getText(
            self, "Effective Date", "Effective from (YYYY-MM-DD):", text="2025-01-01"
        )
        if not ok2 or not eff.strip():
            return
        conn = connect(self._db_path)
        try:
            secs = companies_repo.list_securities(conn, self._selected_id)
            sec = (
                secs[0]
                if secs
                else companies_repo.create_security(conn, issuer_id=self._selected_id)
            )
            idents = companies_repo.list_identifiers(conn, sec.id)
            ex = idents[-1].exchange if idents else "DEMO"
            companies_svc.record_ticker_rename(
                conn,
                security_id=sec.id,
                exchange=ex,
                new_ticker=new_tk.strip(),
                effective_from=eff.strip(),
            )
        except (EntityError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(self, "Ticker Rename Rejected", str(exc))
            return
        finally:
            conn.close()
        self.refresh()
        self.universe_changed.emit()

    def _toggle_archive(self) -> None:
        if self._db_path is None or self._selected_id is None:
            return
        conn = connect(self._db_path)
        try:
            iss = companies_repo.get_issuer(conn, self._selected_id)
            companies_repo.archive_issuer(conn, iss.id, archived=not iss.is_archived)
        finally:
            conn.close()
        self.refresh()
        self.universe_changed.emit()
