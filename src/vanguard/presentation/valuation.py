"""Valuation tab: corporate DCF, equity bridge, sensitivity heatmap, peers, snapshots."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QLayout, QLayoutItem

from vanguard.application.bank_valuation import run_demo_bank_valuation
from vanguard.application.forecast import demo_hand_calc_assumptions, ensure_base_scenario
from vanguard.application.valuation import ValuationBundle, run_corporate_valuation
from vanguard.domain.engine.bank_valuation import corporate_fcff_eligible_for_bank
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace_adapters import dcf_trace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.export import new_report_directory
from vanguard.infrastructure.repositories import companies_repo, forecast_repo
from vanguard.infrastructure.valuation_pdf import write_valuation_snapshot_pdf
from vanguard.presentation.academy_card import AcademyLessonDialog
from vanguard.presentation.formula_inspector import (
    bind_cell,
    bind_label,
    enable_table_inspector,
    inspect,
)
from vanguard.presentation.theme import tokens_for


def scenario_text(name: str, kind: str) -> str:
    """'Base' when the scenario name equals its kind; otherwise 'Upside (Bull)'."""
    if name.strip().casefold() == kind.strip().casefold():
        return name
    return f"{name} ({kind})"


class FlowLayout(QLayout):
    """Left-to-right layout that wraps onto new rows when the width is too small.

    Keeps every button at its full size hint, so labels are never clipped in a
    narrow window (e.g. 1024x720).
    """

    def __init__(self, parent: QtWidgets.QWidget | None = None, spacing: int = 8) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, *, test_only: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = area.x(), area.y(), 0
        gap = self.spacing()
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + gap
            if next_x - gap > area.right() + 1 and line_h > 0:
                x = area.x()
                y = y + line_h + gap
                next_x = x + hint.width() + gap
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


def _fmt(val: Decimal | None, places: int = 2) -> str:
    if val is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(val.quantize(q), "f")


class HeatmapWidget(QtWidgets.QWidget):
    """WACC × g sensitivity grid; invalid cells hatched and labelled N/A.

    Colours follow the active theme (light ivory/white or dark surface). Axis labels
    use one consistent text colour; positive values are green, negative values red.
    """

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._bundle: ValuationBundle | None = None
        self._theme = "light"
        self.setMinimumHeight(150)
        self.setToolTip("ⓘ Click a sensitivity cell to inspect its exact calculation.")

    def set_bundle(self, bundle: ValuationBundle | None) -> None:
        self._bundle = bundle
        self.update()

    def set_theme(self, theme_name: str) -> None:
        self._theme = "dark" if theme_name == "dark" else "light"
        self.update()

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        b = self._bundle
        if b is None or event.button() != Qt.MouseButton.LeftButton:
            return
        hm = b.heatmap
        rows, cols = len(hm.rows_wacc), len(hm.cols_growth)
        if not rows or not cols:
            return
        x, y = event.position().x() - 64, event.position().y() - 28
        ch = max(16, min(64, (self.height() - 36) // rows))
        cw = max(36, (self.width() - 72) // cols)
        i, j = int(y // ch), int(x // cw)
        if 0 <= i < rows and 0 <= j < cols:
            cell = hm.cells[i * cols + j]
            if cell.calculation is not None:
                inspect(
                    self,
                    dcf_trace(cell.calculation, "ev" if hm.output == "enterprise_value" else "vps"),
                    _fmt(cell.value),
                )
            else:
                QtWidgets.QMessageBox.information(
                    self,
                    "Sensitivity unavailable",
                    "WACC must exceed perpetual growth. No terminal value was calculated.",
                )

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        t = tokens_for(self._theme)
        dark = self._theme == "dark"
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(t["surface"]))
        b = self._bundle
        if b is None:
            p.setPen(QColor(t["muted"]))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No sensitivity data")
            return
        hm = b.heatmap
        rows, cols = len(hm.rows_wacc), len(hm.cols_growth)
        if rows == 0 or cols == 0:
            return
        left, top = 64, 28

        # Shrink rows to fit the available height so the last row is never clipped.
        ch = max(16, min(64, (self.height() - top - 8) // rows))
        cw = max(36, (self.width() - left - 8) // cols)
        axis_font = QtGui.QFont("Inter", 9)
        value_font = QtGui.QFont("JetBrains Mono", 10)
        label_colour = QColor(t["text"])
        cell_bg = QColor("#2A2125" if dark else "#FBF8F1")
        na_bg = QColor("#332A22" if dark else "#F3EEE4")
        p.setFont(axis_font)
        p.setPen(label_colour)
        for j, g in enumerate(hm.cols_growth):
            p.drawText(left + j * cw, 18, f"g={_fmt(g, 3)}")
        idx = 0
        for i, w in enumerate(hm.rows_wacc):
            p.setFont(axis_font)
            p.setPen(label_colour)
            p.drawText(4, top + i * ch + ch // 2 + 4, f"{_fmt(w, 3)}")
            for j in range(cols):
                cell = hm.cells[idx]
                idx += 1
                rect = QRect(left + j * cw, top + i * ch, cw - 2, ch - 2)
                if cell.status is MetricStatus.NA or cell.value is None:
                    p.fillRect(rect, na_bg)
                    # hatch
                    pen = QPen(QColor(t["brass"]))
                    pen.setWidth(1)
                    p.setPen(pen)
                    for k in range(-ch, cw + ch, 6):
                        p.drawLine(rect.left() + k, rect.bottom(), rect.left() + k + ch, rect.top())
                    p.setFont(axis_font)
                    p.setPen(QColor(t["muted"]))
                    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "N/A")
                else:
                    p.fillRect(rect, cell_bg)
                    p.setFont(value_font)
                    negative = cell.value < 0
                    p.setPen(QColor(t["adverse"] if negative else t["positive"]))
                    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, _fmt(cell.value))
                p.setPen(QPen(QColor(t["border"]), 1))
                p.drawRect(rect)


class ValuationPage(QtWidgets.QWidget):
    """Live Valuation tab for corporate DCF (Level 04)."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._db_path: Path | None = None
        self._workspace_dir: Path | None = None
        self._issuer_id: str = ""
        self._bundle: ValuationBundle | None = None

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        head = QtWidgets.QVBoxLayout()
        title_row = QtWidgets.QHBoxLayout()
        self.title_lbl = QtWidgets.QLabel("Valuation — Corporate DCF")
        self.title_lbl.setObjectName("pageTitle")
        self.title_lbl.setStyleSheet(
            "font-family: 'Libre Baskerville'; font-size: 18px; font-weight: 700; color: #781D35;"
        )
        self.title_lbl.setWordWrap(True)
        title_row.addWidget(self.title_lbl, 1)
        self.status_lbl = QtWidgets.QLabel("Status: —")
        title_row.addWidget(self.status_lbl)
        head.addLayout(title_row)
        actions = FlowLayout(spacing=8)
        for mid, label in (
            ("CORP.FCFF", "Learn: FCFF"),
            ("CORP.DCF_TERMINAL", "Learn: Terminal"),
            ("CORP.DCF_EV", "Learn: EV"),
            ("CORP.EquityBridge", "Learn: Bridge"),
        ):
            btn = QtWidgets.QPushButton(label)
            btn.clicked.connect(lambda _=False, m=mid: self._learn(m))
            actions.addWidget(btn)
        self.run_btn = QtWidgets.QPushButton("Run valuation")
        self.run_btn.clicked.connect(self._reload)
        actions.addWidget(self.run_btn)
        self.pdf_btn = QtWidgets.QPushButton("Save snapshot PDF")
        self.pdf_btn.clicked.connect(self._save_pdf)
        actions.addWidget(self.pdf_btn)
        head.addLayout(actions)
        root.addLayout(head)

        self.disclaimer = QtWidgets.QLabel(
            "WACC is entered by the owner with source — never computed. "
            "Terminal value requires WACC > growth. "
            "Price comparison is not a Buy/Hold/Sell recommendation. "
            "Forecasts and valuations are assumptions, not facts."
        )
        self.disclaimer.setWordWrap(True)
        self.disclaimer.setObjectName("kvKey")
        root.addWidget(self.disclaimer)

        # KPI strip
        self.kpi_row = QtWidgets.QHBoxLayout()
        self._kpis: dict[str, QtWidgets.QLabel] = {}
        for key, label in (
            ("wacc", "WACC"),
            ("g", "Terminal g"),
            ("ev", "Enterprise value"),
            ("eq", "Equity value"),
            ("vps", "Value / share"),
            ("price", "Price ref"),
        ):
            card = QtWidgets.QFrame()
            card.setObjectName("card")
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            kl = QtWidgets.QLabel(label)
            kl.setObjectName("kvKey")
            kl.setWordWrap(True)
            kl.setToolTip(label)
            cl.addWidget(kl)
            vl = QtWidgets.QLabel("—")
            vl.setStyleSheet("font-size: 16px; font-weight: 700;")
            vl.setWordWrap(True)
            cl.addWidget(vl)
            self._kpis[key] = vl
            self.kpi_row.addWidget(card, 1)
        root.addLayout(self.kpi_row)

        tabs = QtWidgets.QTabWidget()
        tabs.setDocumentMode(True)

        # DCF detail
        dcf_w = QtWidgets.QWidget()
        dcf_l = QtWidgets.QVBoxLayout(dcf_w)
        self.dcf_table = QtWidgets.QTableWidget()
        self.dcf_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        dcf_l.addWidget(self.dcf_table)
        self.warn_lbl = QtWidgets.QLabel("")
        self.warn_lbl.setWordWrap(True)
        dcf_l.addWidget(self.warn_lbl)
        tabs.addTab(dcf_w, "DCF && Bridge")

        # Heatmap
        hm_w = QtWidgets.QWidget()
        hm_l = QtWidgets.QVBoxLayout(hm_w)
        hm_l.addWidget(
            QtWidgets.QLabel("Sensitivity: value per share (invalid cells = N/A, hatched)")
        )
        self.heatmap = HeatmapWidget()
        hm_l.addWidget(self.heatmap, 1)
        tabs.addTab(hm_w, "Sensitivity")

        # Peers
        peer_w = QtWidgets.QWidget()
        peer_l = QtWidgets.QVBoxLayout(peer_w)
        self.peer_table = QtWidgets.QTableWidget()
        self.peer_table.setColumnCount(6)
        self.peer_table.setHorizontalHeaderLabels(
            ["Peer", "Metric", "Value", "As of", "Reason", "Status"]
        )
        self.peer_table.horizontalHeader().setStretchLastSection(True)
        self.peer_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        peer_l.addWidget(self.peer_table)
        peer_note = QtWidgets.QLabel(
            "Peer multiples are manual and dated. Negative/zero earnings → P/E N/A. No market screen."
        )
        peer_note.setWordWrap(True)
        peer_note.setObjectName("kvKey")
        peer_l.addWidget(peer_note)
        tabs.addTab(peer_w, "Comparables")

        root.addWidget(tabs, 1)

    def set_workspace(self, db_path: Path, workspace_dir: Path) -> None:
        self._db_path = db_path
        self._workspace_dir = workspace_dir

    def set_theme(self, theme_name: str) -> None:
        self.heatmap.set_theme(theme_name)

    def select_issuer(self, issuer_id: str) -> None:
        self._issuer_id = issuer_id
        self._reload()

    def _reload(self) -> None:
        if self._db_path is None or not self._issuer_id:
            return
        conn = connect(self._db_path, create=False)
        try:
            iss = companies_repo.get_issuer(conn, self._issuer_id)
            if iss is not None and iss.model_type == "bank":
                eligible, reason, _status = corporate_fcff_eligible_for_bank()
                bank_view = run_demo_bank_valuation(conn, self._issuer_id, persist=False)
                self._bundle = None
                ddm = bank_view.bundle.ddm.value_per_share if bank_view.bundle.ddm else None
                ri = bank_view.bundle.ri.value if bank_view.bundle.ri else None
                self.warn_lbl.setText(
                    f"Bank issuer — corporate FCFF {'eligible' if eligible else 'BLOCKED'}: {reason}. "
                    f"Use Banking → Valuation for DDM/RI "
                    f"(demo DDM={_fmt(ddm)}, RI={_fmt(ri)}). Ke labelled cost of equity (Ke)."
                )
                self.warn_lbl.setWordWrap(True)
                return
            fb = ensure_base_scenario(
                conn, self._issuer_id, assumptions=demo_hand_calc_assumptions(), horizon=5
            )
            self._bundle = run_corporate_valuation(
                conn, self._issuer_id, forecast_bundle=fb, use_demo_defaults=True
            )
        except Exception as exc:  # noqa: BLE001
            self.warn_lbl.setText(f"Valuation unavailable: {exc}")
            self._bundle = None
            return
        finally:
            conn.close()
        self._render()

    def _render(self) -> None:
        b = self._bundle
        if b is None:
            return
        r = b.result
        self.title_lbl.setText(
            f"Valuation — {scenario_text(b.forecast.scenario.name, b.forecast.scenario.kind)} · "
            f"{r.currency} · rev {b.forecast.revision.revision_no}"
        )
        color = {
            MetricStatus.READY: "#177653",
            MetricStatus.QUALIFIED: "#8A6A12",
            MetricStatus.BLOCKED: "#B94B50",
        }.get(r.status, "#5C6570")
        self.status_lbl.setText(f"Status: {r.status.value}")
        self.status_lbl.setStyleSheet(f"font-weight: 700; color: {color};")

        self._kpis["wacc"].setText(_fmt(r.wacc, 4))
        self._kpis["g"].setText(_fmt(r.growth, 4))
        self._kpis["ev"].setText(_fmt(r.enterprise_value))
        self._kpis["eq"].setText(_fmt(r.equity_value))
        self._kpis["vps"].setText(_fmt(r.value_per_share))
        if r.price and r.price.price is not None:
            self._kpis["price"].setText(f"{_fmt(r.price.price)} ({r.price_status.value})")
            self._kpis["price"].setToolTip(
                f"Price {_fmt(r.price.price)} as of {r.price.as_of} — status "
                f"{r.price_status.value}. Comparison only, not a recommendation."
            )
            self._kpis["price"].setAccessibleDescription(
                f"Price reference status {r.price_status.value}"
            )
        else:
            self._kpis["price"].setText("N/A")
            self._kpis["price"].setToolTip("No dated price reference entered")

        for key in ("wacc", "g", "ev", "eq", "vps", "price"):
            bind_label(self._kpis[key], dcf_trace(r, key), lambda: self._db_path)
        # DCF table: year FCFF / PV + bridge
        rows: list[tuple[str, str]] = []
        for y, v in r.fcff_by_year:
            rows.append((f"FCFF FY{y}", _fmt(v)))
        for y, v in r.pv_fcff_by_year:
            rows.append((f"PV FCFF FY{y}", _fmt(v)))
        if r.gordon_tv:
            rows.append((f"Gordon TV ({r.gordon_tv.status.value})", _fmt(r.gordon_tv.value)))
        if r.exit_tv and r.exit_tv.value is not None:
            rows.append(("Exit-multiple TV (separate)", _fmt(r.exit_tv.value)))
        rows.append(("PV of TV", _fmt(r.pv_tv)))
        rows.append(("Enterprise value", _fmt(r.enterprise_value)))
        for it in r.bridge_items:
            rows.append((f"Bridge: {it.label}", _fmt(it.amount)))
        rows.append(("Equity value", _fmt(r.equity_value)))
        rows.append((f"Shares ({r.shares.as_of})", _fmt(r.shares.shares, 4)))
        rows.append(("Value per share", _fmt(r.value_per_share)))
        if r.price_comparison is not None:
            rows.append(
                (
                    "Upside/(downside) vs price (not a recommendation)",
                    _fmt(r.price_comparison, 4),
                )
            )

        self.dcf_table.setColumnCount(2)
        self.dcf_table.setHorizontalHeaderLabels(["Item", "Value"])
        self.dcf_table.setRowCount(len(rows))
        for i, (label, value_text) in enumerate(rows):
            self.dcf_table.setItem(i, 0, QtWidgets.QTableWidgetItem(label))
            cell = QtWidgets.QTableWidgetItem(value_text)
            try:
                bind_cell(cell, dcf_trace(r, label))
            except KeyError:
                pass  # no captured calculation for this row
            self.dcf_table.setItem(i, 1, cell)
        enable_table_inspector(self.dcf_table, lambda: self._db_path)
        self.dcf_table.resizeColumnsToContents()
        self.warn_lbl.setText(" · ".join(r.warnings) if r.warnings else "No warnings.")

        # Heatmap
        self.heatmap.set_bundle(b)

        # Peers
        self.peer_table.setRowCount(len(r.peer_multiples))
        implied = {name: (val, st) for name, val, st in r.peer_implied}
        for i, peer in enumerate(r.peer_multiples):
            key = f"{peer.peer_name}:{peer.metric}"
            _imp = implied.get(key)
            st = _imp[1] if _imp is not None else MetricStatus.READY
            status_text = st.value if hasattr(st, "value") else str(st)
            vals: list[str] = [
                peer.peer_name,
                peer.metric,
                _fmt(peer.value, 2),
                peer.as_of,
                peer.inclusion_reason,
                status_text,
            ]
            for c, cell_text in enumerate(vals):
                item = QtWidgets.QTableWidgetItem(cell_text)
                if st is MetricStatus.NA:
                    item.setForeground(QBrush(QColor("#5C6570")))
                self.peer_table.setItem(i, c, item)

    def _save_pdf(self) -> None:
        if self._bundle is None or self._workspace_dir is None:
            return
        out = new_report_directory(self._workspace_dir, "valuation")
        path = out / f"valuation_snapshot_{self._bundle.valuation_run_id}.pdf"
        sha = write_valuation_snapshot_pdf(
            path,
            self._bundle,
            title=f"Valuation snapshot — {self._issuer_id}",
        )
        path.chmod(0o400)
        if self._db_path is not None:
            conn = connect(self._db_path, create=False)
            try:
                forecast_repo.save_model_snapshot(
                    conn,
                    kind="valuation",
                    run_id=self._bundle.valuation_run_id,
                    issuer_id=self._issuer_id,
                    title=path.name,
                    assumptions={"wacc": _fmt(self._bundle.result.wacc, 4)},
                    result={"vps": _fmt(self._bundle.result.value_per_share)},
                    pdf_path=path.relative_to(self._workspace_dir).as_posix(),
                    pdf_sha256=sha,
                )
                conn.commit()
            finally:
                conn.close()
        QtWidgets.QMessageBox.information(
            self,
            "Snapshot saved",
            f"Saved {path.name}\nSHA-256 {sha[:16]}…",
        )

    def _learn(self, metric_id: str) -> None:
        if self._db_path is None:
            return
        conn = connect(self._db_path, create=False)
        try:
            dlg = AcademyLessonDialog(conn, metric_id, live_result=None, parent=self)
            dlg.exec()
        finally:
            conn.close()
