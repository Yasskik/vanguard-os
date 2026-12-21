"""A4 PDF bank report snapshot (immutable evidence). Must setResolution(150)."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen
from PySide6.QtWidgets import QApplication

from vanguard.application.bank_stress import BankStressBundle
from vanguard.application.bank_valuation import BankValuationView
from vanguard.application.banking import BankWorkspaceBundle
from vanguard.domain.engine.results import MetricStatus

INK = QColor("#161A20")
MUTED = QColor("#5A616C")
BURGUNDY = QColor("#781D35")
BRASS = QColor("#C9A24D")
RULE = QColor("#D5CDBE")
HEADER_BG = QColor("#F5EFE2")
ADVERSE = QColor("#B94B50")
GREEN = QColor("#177653")


def _load_fonts() -> None:
    from PySide6.QtGui import QFontDatabase

    here = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    for f in sorted(here.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


def _ensure_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        import sys

        app = QApplication(sys.argv[:1])
    return app  # type: ignore[return-value]


def _fmt(x: Decimal | None, places: int = 2) -> str:
    if x is None:
        return "N/A"
    q = Decimal(1).scaleb(-places)
    return format(x.quantize(q), "f")


def _fmt_pct(x: Decimal | None) -> str:
    if x is None:
        return "N/A"
    return f"{(x * Decimal(100)).quantize(Decimal('0.01'))}%"


def write_bank_report_pdf(
    path: Path,
    workspace: BankWorkspaceBundle,
    stress: BankStressBundle | None,
    valuation: BankValuationView | None,
    *,
    title: str = "",
) -> str:
    """Write a multi-page A4 bank report; returns sha256 hex of the file.

    CRITICAL: writer.setResolution(150) — Qt default 1200 dpi squashes text
    (Level 04 lesson). Layout coordinates assume 150 dpi.
    """
    _ensure_app()
    _load_fonts()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(150)
    writer.setPageMargins(QMarginsF(16, 14, 16, 14), QPageLayout.Unit.Millimeter)
    writer.setTitle(title or "VANGUARD OS Bank Report")
    writer.setCreator("VANGUARD OS 0.5.0")
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    rect = painter.viewport()
    w = float(rect.width())
    h = float(rect.height())
    total_pages = 4

    def footer(page: int) -> None:
        painter.setPen(MUTED)
        painter.setFont(QFont("Inter", 8))
        painter.drawText(
            QRectF(0, h - 28, w, 20),
            Qt.AlignmentFlag.AlignLeft,
            f"{workspace.issuer_code} · Bank report · Offline · "
            f"{'SAMPLE MODE' if workspace.sample_mode else 'Actual'}",
        )
        painter.drawText(
            QRectF(0, h - 28, w, 20),
            Qt.AlignmentFlag.AlignRight,
            f"Page {page} / {total_pages}",
        )

    def header(subtitle: str) -> float:
        painter.fillRect(QRectF(0, 0, w, 54), HEADER_BG)
        painter.setPen(BURGUNDY)
        painter.setFont(QFont("Libre Baskerville", 14, QFont.Weight.Bold))
        painter.drawText(
            QRectF(12, 0, w * 0.45, 54),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "VANGUARD OS",
        )
        # Section subtitle sits on the right of the band so it never overlaps the wordmark.
        painter.setPen(MUTED)
        painter.setFont(QFont("Inter", 9))
        painter.drawText(
            QRectF(w * 0.45, 0, w * 0.55 - 12, 54),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )
        painter.setPen(QPen(BRASS, 2))
        painter.drawLine(0, 54, int(w), 54)
        return 68.0

    # ---- Page 1: Cover & KPIs ----
    y = header("Bank report — cover & profile")
    painter.setPen(INK)
    painter.setFont(QFont("Libre Baskerville", 16, QFont.Weight.Bold))
    painter.drawText(
        QRectF(0, y, w, 36),
        Qt.AlignmentFlag.AlignLeft,
        title or f"Bank report — {workspace.issuer_name}",
    )
    y += 40
    painter.setFont(QFont("Inter", 11))
    painter.setPen(MUTED)
    badge = "SAMPLE MODE" if workspace.sample_mode else "Actual workspace"
    painter.drawText(
        QRectF(0, y, w, 24),
        Qt.AlignmentFlag.AlignLeft,
        f"{workspace.issuer_code} · {workspace.institution_variant} · "
        f"{workspace.model_type} · {badge}",
    )
    y += 28
    if workspace.partial_fixture or workspace.mapping_note:
        painter.setPen(ADVERSE)
        painter.setFont(QFont("Inter", 10))
        note = workspace.mapping_note or "Partial bank fixture — not full statements"
        br = painter.boundingRect(
            QRectF(0, y, w, 80),
            int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
            note,
        )
        painter.drawText(
            QRectF(0, y, w, max(28.0, br.height() + 4)),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            note,
        )
        y += max(28.0, br.height() + 10)

    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    painter.drawText(QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "Key bank ratios")
    y += 28

    kpi_ids = [
        "BANK.NIM",
        "BANK.ROE",
        "BANK.NPL",
        "BANK.COVERAGE",
        "BANK.LOAN_DEPOSIT",
        "BANK.CAR",
        "BANK.ROA",
        "BANK.COST_INCOME",
    ]
    painter.fillRect(QRectF(0, y, w, 28), HEADER_BG)
    painter.setFont(QFont("Inter", 9, QFont.Weight.Bold))
    painter.setPen(INK)
    painter.drawText(QRectF(8, y + 6, w * 0.35, 18), Qt.AlignmentFlag.AlignLeft, "Metric")
    painter.drawText(QRectF(w * 0.38, y + 6, w * 0.2, 18), Qt.AlignmentFlag.AlignLeft, "Value")
    painter.drawText(
        QRectF(w * 0.58, y + 6, w * 0.4, 18), Qt.AlignmentFlag.AlignLeft, "Status / note"
    )
    y += 30
    painter.setFont(QFont("Inter", 9))
    note_x = w * 0.58
    note_w = w - note_x - 8
    wrap_flags = int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap)
    for kid in kpi_ids:
        m = workspace.kpis.get(kid)
        if m is None:
            continue
        val = m.format_display()
        note = m.warnings[0] if m.warnings else m.definition
        status_note = f"{m.status.value} — {note}"
        # Full note text, wrapped onto extra lines; the row grows to fit it.
        br = painter.boundingRect(QRectF(note_x, y, note_w, 400), wrap_flags, status_note)
        row_h = max(22.0, br.height() + 6)
        painter.setPen(INK)
        painter.drawText(QRectF(8, y, w * 0.35, 18), Qt.AlignmentFlag.AlignLeft, m.metric_id)
        if m.status is MetricStatus.NA or m.value is None:
            painter.setPen(MUTED)
        elif m.value is not None and m.value < 0:
            painter.setPen(ADVERSE)
        else:
            painter.setPen(INK)
        painter.drawText(QRectF(w * 0.38, y, w * 0.2, 18), Qt.AlignmentFlag.AlignLeft, val)
        painter.setPen(MUTED)
        painter.drawText(QRectF(note_x, y, note_w, row_h), wrap_flags, status_note)
        y += row_h
    footer(1)

    # ---- Page 2: Evidence & capital ----
    writer.newPage()
    y = header("Evidence table & capital disclosure")
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    painter.drawText(QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "Source-linked bank figures")
    y += 28
    painter.fillRect(QRectF(0, y, w, 26), HEADER_BG)
    painter.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    painter.setPen(INK)
    cols = [
        ("Raw label", 0.22),
        ("Account", 0.22),
        ("Value", 0.12),
        ("CCY", 0.08),
        ("Period", 0.14),
        ("Source", 0.22),
    ]
    x = 4.0
    for label, frac in cols:
        painter.drawText(QRectF(x, y + 5, w * frac, 16), Qt.AlignmentFlag.AlignLeft, label)
        x += w * frac
    y += 28
    painter.setFont(QFont("Inter", 8))
    wrap8 = int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap)
    for f in workspace.facts:
        if y > h - 60:
            break
        x = 4.0
        vals = [
            f.raw_label,
            f.account_id,
            _fmt(f.value),
            f.currency,
            f.period_end,
            f.source_note or "",
        ]
        painter.setPen(INK)
        row_h = 18.0
        for val, (_, frac) in zip(vals, cols, strict=True):
            br = painter.boundingRect(QRectF(x, y, w * frac - 6, 200), wrap8, val)
            row_h = max(row_h, br.height() + 4)
            x += w * frac
        x = 4.0
        for val, (_, frac) in zip(vals, cols, strict=True):
            painter.drawText(QRectF(x, y, w * frac - 6, row_h), wrap8, val)
            x += w * frac
        y += row_h

    y += 12
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    painter.drawText(QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "Capital disclosure")
    y += 28
    car = workspace.kpis.get("BANK.CAR")
    painter.setFont(QFont("Inter", 10))
    painter.setPen(INK)
    lines = [
        f"Computed CAR: {car.format_display() if car else 'N/A'} ({car.status.value if car else 'N/A'})",
        "No hardcoded prudential threshold. Compare only with a documented requirement you enter.",
        "Book equity is never substituted for eligible regulatory capital.",
    ]
    for line in lines:
        painter.drawText(
            QRectF(0, y, w, 20), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, line
        )
        y += 22
    footer(2)

    # ---- Page 3: Stress ----
    writer.newPage()
    y = header("Educational stress scenarios")
    painter.setPen(ADVERSE)
    painter.setFont(QFont("Inter", 10, QFont.Weight.Bold))
    painter.drawText(
        QRectF(0, y, w, 24),
        Qt.AlignmentFlag.AlignLeft,
        "Educational scenario — not a supervisory stress test.",
    )
    y += 28
    if stress is None:
        painter.setPen(MUTED)
        painter.drawText(
            QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "No stress run in this snapshot."
        )
    else:
        painter.fillRect(QRectF(0, y, w, 26), HEADER_BG)
        painter.setFont(QFont("Inter", 8, QFont.Weight.Bold))
        painter.setPen(INK)
        headers = ["Line", "Base", "Adverse", "Favorable"]
        cw = w / 4.0
        for i, lab in enumerate(headers):
            painter.drawText(
                QRectF(i * cw + 6, y + 5, cw - 10, 16), Qt.AlignmentFlag.AlignLeft, lab
            )
        y += 28
        rows = [
            ("Net interest income", "net_interest_income"),
            ("Pre-tax profit", "pre_tax_profit"),
            ("Tax", "tax"),
            ("Net income", "net_income"),
            ("Dividends", "dividends"),
            ("Closing equity", "closing_equity"),
            ("Deposits closing", "deposits_closing"),
            ("ROE (avg equity)", "roe_avg_equity"),
        ]
        painter.setFont(QFont("Inter", 9))
        for label, attr in rows:
            painter.setPen(INK)
            painter.drawText(QRectF(6, y, cw - 10, 18), Qt.AlignmentFlag.AlignLeft, label)
            for i, case in enumerate(("Base", "Adverse", "Favorable"), start=1):
                r = stress.cases.get(case)
                raw = getattr(r, attr, None) if r else None
                cell_val: Decimal | None = raw if isinstance(raw, Decimal) else None
                if attr == "roe_avg_equity":
                    text = _fmt_pct(cell_val)
                else:
                    text = _fmt(cell_val)
                painter.setPen(ADVERSE if case == "Adverse" else INK)
                painter.drawText(
                    QRectF(i * cw + 6, y, cw - 10, 18), Qt.AlignmentFlag.AlignLeft, text
                )
            y += 20
        y += 10
        painter.setPen(MUTED)
        painter.setFont(QFont("Inter", 9))
        base = stress.cases.get("Base")
        car_note = base.car_forecast_status if base else "Unsupported"
        painter.drawText(
            QRectF(0, y, w, 40),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            f"Regulatory CAR forecast: {car_note}. "
            f"Equity proxy labelled: {base.equity_proxy_note if base else 'n/a'}. "
            "Impairment hits profit once — never deducted again from equity.",
        )
    footer(3)

    # ---- Page 4: Valuation & limitations ----
    writer.newPage()
    y = header("Bank valuation (Ke) & limitations")
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    painter.drawText(QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "Equity valuation methods")
    y += 28
    painter.setFont(QFont("Inter", 10))
    painter.setPen(INK)
    if valuation is None:
        painter.setPen(MUTED)
        painter.drawText(
            QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "No valuation in this snapshot."
        )
        y += 28
    else:
        b = valuation.bundle
        ddm_v = _fmt(b.ddm.value_per_share if b.ddm else None, 2) if b.ddm else "N/A"
        ri_v = _fmt(b.ri.value if b.ri else None, 2) if b.ri else "N/A"
        lines = [
            f"Discount rate label: {b.ke_label} (never WACC).",
            f"DDM (G018 demo): {ddm_v} per share — status {b.ddm.status.value if b.ddm else 'N/A'}",
            f"Residual income (G019 demo): {ri_v} — status {b.ri.status.value if b.ri else 'N/A'}",
            f"Corporate FCFF: {'eligible' if b.fcff_eligible else 'BLOCKED'}.",
            b.fcff_block_reason,
            "No Buy/Hold/Sell output. No automatic averaging of methods.",
        ]
        for line in lines:
            br = painter.boundingRect(
                QRectF(0, y, w, 80),
                int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap),
                line,
            )
            painter.drawText(
                QRectF(0, y, w, max(24.0, br.height() + 4)),
                Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
                line,
            )
            y += max(24.0, br.height() + 8)

    y += 8
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    painter.drawText(
        QRectF(0, y, w, 24), Qt.AlignmentFlag.AlignLeft, "Limitations & owner judgment"
    )
    y += 28
    painter.setFont(QFont("Inter", 10))
    painter.setPen(INK)
    lims = [
        "Fixture gaps: ROA/ROE/cost-to-income may be N/A without income statement and averages.",
        "Stress and valuation demos use labelled synthetic educational assumptions.",
        "Islamic/participation labels map only with recorded evidence.",
        "Currency shown as printed; no conversion.",
        "Owner judgment, strengths and risks are recorded by you — not generated as advice.",
    ]
    for line in lims:
        painter.drawText(
            QRectF(0, y, w, 28),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            "• " + line,
        )
        y += 26
    footer(4)

    painter.end()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest
