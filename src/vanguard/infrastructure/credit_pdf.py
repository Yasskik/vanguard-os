"""A4 PDF credit memo snapshot. Must call writer.setResolution(150)."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
from PySide6.QtWidgets import QApplication

from vanguard.application.credit import CreditWorkspaceBundle
from vanguard.domain.engine.registry import REGISTRY_VERSION

INK = QColor("#161A20")
MUTED = QColor("#5A616C")
BURGUNDY = QColor("#781D35")
BRASS = QColor("#C9A24D")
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


def _fmt_x(x: Decimal | None) -> str:
    if x is None:
        return "N/A"
    # Display 2 dp (stored values remain exact elsewhere)
    return f"{x.quantize(Decimal('0.01'))}x"


def write_credit_memo_pdf(
    path: Path,
    bundle: CreditWorkspaceBundle,
    *,
    title: str = "",
    owner_verdict: str = "",
) -> str:
    """Write multi-page A4 credit memo; returns sha256 hex. setResolution(150) required."""
    _ensure_app()
    _load_fonts()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(150)
    writer.setPageMargins(QMarginsF(16, 14, 16, 14), QPageLayout.Unit.Millimeter)
    writer.setTitle(title or "VANGUARD OS Credit Memo")
    writer.setCreator("VANGUARD OS 0.6.0")
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    rect = painter.viewport()
    w = float(rect.width())
    h = float(rect.height())
    total_pages = 4
    label = bundle.lending_label.upper()

    def footer(page: int) -> None:
        painter.setPen(MUTED)
        painter.setFont(QFont("Inter", 8))
        painter.drawText(
            QRectF(0, h - 28, w, 20),
            Qt.AlignmentFlag.AlignLeft,
            f"{bundle.issuer_code} · Credit memo · {label} · Offline · "
            f"{'SAMPLE MODE' if bundle.sample_mode else 'Actual workspace'}",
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
        painter.setPen(MUTED)
        painter.setFont(QFont("Inter", 9))
        painter.drawText(
            QRectF(w * 0.45, 0, w * 0.55 - 12, 54),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )
        painter.setPen(BRASS)
        painter.drawRect(QRectF(0, 54, w, 2))
        return 70.0

    def draw_banner(y: float, text: str) -> float:
        painter.fillRect(QRectF(0, y, w, 36), QColor("#F8E8EC"))
        painter.setPen(BURGUNDY)
        painter.setFont(QFont("Inter", 10, QFont.Weight.Bold))
        painter.drawText(
            QRectF(12, y, w - 24, 36),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            text,
        )
        return y + 48

    # Page 1 — cover
    y = header("Credit memo")
    if bundle.lending_label == "Hypothetical":
        y = draw_banner(
            y,
            "HYPOTHETICAL LOAN — educational analysis, not an actual lending decision.",
        )
    else:
        y = draw_banner(y, "Actual loan terms as entered — owner analysis, not a lender decision.")
    painter.setPen(INK)
    painter.setFont(QFont("Libre Baskerville", 16, QFont.Weight.Bold))
    painter.drawText(QRectF(12, y, w - 24, 32), Qt.AlignmentFlag.AlignLeft, bundle.issuer_name)
    y += 36
    painter.setFont(QFont("Inter", 10))
    painter.setPen(MUTED)
    lines = [
        f"Issuer: {bundle.issuer_code} ({bundle.model_type})",
        f"Lending label: {bundle.lending_label}",
        f"Currency: {bundle.dossier.currency if bundle.dossier else '—'}",
        f"Purpose: {bundle.dossier.purpose if bundle.dossier else '—'}",
        f"Registry {REGISTRY_VERSION} · Model credit 1.0.0",
        "SAMPLE MODE" if bundle.sample_mode else "Workspace data",
    ]
    for line in lines:
        painter.drawText(QRectF(12, y, w - 24, 20), Qt.AlignmentFlag.AlignLeft, line)
        y += 22
    y += 8
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Inter", 11, QFont.Weight.Bold))
    painter.drawText(QRectF(12, y, w - 24, 22), Qt.AlignmentFlag.AlignLeft, "Limitations")
    y += 26
    painter.setPen(INK)
    painter.setFont(QFont("Inter", 9))
    for note in (
        "No automatic approve/decline or probability of default.",
        "No silent FX conversion; loan and CFADS currencies must match.",
        "Existing debt without a schedule is N/A, not zero.",
        "Demo terms are synthetic and educational.",
    ):
        painter.drawText(QRectF(12, y, w - 24, 18), Qt.AlignmentFlag.AlignLeft, "• " + note)
        y += 20
    footer(1)

    # Page 2 — schedule
    writer.newPage()
    y = header("Loan schedule")
    y = draw_banner(y, f"{label} · schedule")
    painter.setPen(INK)
    painter.setFont(QFont("Inter", 9))
    if bundle.facility:
        painter.drawText(
            QRectF(12, y, w - 24, 18),
            Qt.AlignmentFlag.AlignLeft,
            f"{bundle.facility.name} · principal {bundle.facility.principal_text} "
            f"{bundle.facility.currency} · {bundle.facility.amortization_type}",
        )
        y += 22
        painter.setPen(MUTED)
        painter.drawText(
            QRectF(12, y, w - 24, 18),
            Qt.AlignmentFlag.AlignLeft,
            bundle.facility.source_or_rationale[:120],
        )
        y += 26
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    headers = ["Date", "Opening", "Interest", "Principal", "Service", "Closing"]
    cols = [0.18, 0.14, 0.14, 0.14, 0.14, 0.14]
    x0 = 12.0
    for i, (hd, cw) in enumerate(zip(headers, cols, strict=False)):
        painter.drawText(
            QRectF(x0 + sum(cols[:i]) * (w - 24), y, cw * (w - 24), 18),
            Qt.AlignmentFlag.AlignLeft,
            hd,
        )
    y += 20
    painter.setPen(INK)
    painter.setFont(QFont("Inter", 8))
    if bundle.schedule:
        for ln in bundle.schedule.lines:
            vals = [
                ln.payment_date,
                _fmt(ln.opening),
                _fmt(ln.interest),
                _fmt(ln.principal),
                _fmt(ln.debt_service),
                _fmt(ln.closing),
            ]
            for i, (val, cw) in enumerate(zip(vals, cols, strict=False)):
                painter.drawText(
                    QRectF(x0 + sum(cols[:i]) * (w - 24), y, cw * (w - 24), 16),
                    Qt.AlignmentFlag.AlignLeft,
                    val,
                )
            y += 18
    footer(2)

    # Page 3 — coverage
    writer.newPage()
    y = header("Coverage (CFADS / DSCR)")
    y = draw_banner(y, f"{label} · unadjusted and adjusted side by side")
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    for i, hd in enumerate(
        ["Year", "CFADS unadj", "CFADS adj", "Debt svc", "DSCR unadj", "DSCR adj"]
    ):
        painter.drawText(
            QRectF(12 + i * ((w - 24) / 6), y, (w - 24) / 6, 18), Qt.AlignmentFlag.AlignLeft, hd
        )
    y += 20
    painter.setPen(INK)
    painter.setFont(QFont("Inter", 8))
    for pc in bundle.coverage:
        vals = [
            pc.period_label,
            _fmt(pc.cfads.unadjusted),
            _fmt(pc.cfads.adjusted),
            _fmt(pc.debt_service),
            _fmt_x(pc.dscr.unadjusted_dscr),
            _fmt_x(pc.dscr.adjusted_dscr),
        ]
        for i, val in enumerate(vals):
            painter.drawText(
                QRectF(12 + i * ((w - 24) / 6), y, (w - 24) / 6, 16),
                Qt.AlignmentFlag.AlignLeft,
                val,
            )
        y += 18
    y += 12
    if bundle.adverse_note:
        painter.setPen(ADVERSE)
        painter.setFont(QFont("Inter", 9))
        painter.drawText(
            QRectF(12, y, w - 24, 40),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            bundle.adverse_note,
        )
        y += 48
    painter.setPen(BURGUNDY)
    painter.setFont(QFont("Inter", 11, QFont.Weight.Bold))
    painter.drawText(QRectF(12, y, w - 24, 22), Qt.AlignmentFlag.AlignLeft, "Covenants")
    y += 26
    painter.setFont(QFont("Inter", 9))
    painter.setPen(INK)
    if not bundle.covenants:
        painter.drawText(
            QRectF(12, y, w - 24, 18), Qt.AlignmentFlag.AlignLeft, "No covenant threshold entered"
        )
    for c in bundle.covenants:
        painter.drawText(
            QRectF(12, y, w - 24, 36),
            Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
            f"{c.name}: {c.status} (actual {_fmt_x(c.actual)}, threshold {_fmt_x(c.threshold)})",
        )
        y += 40
        painter.setPen(MUTED)
        painter.drawText(
            QRectF(12, y, w - 24, 18),
            Qt.AlignmentFlag.AlignLeft,
            c.note[:90],
        )
        painter.setPen(INK)
        y += 22
    footer(3)

    # Page 4 — judgment
    writer.newPage()
    y = header("Owner judgment")
    y = draw_banner(y, f"{label} · owner verdict only — no automated decision")
    painter.setPen(INK)
    painter.setFont(QFont("Inter", 10))
    verdict = owner_verdict.strip() or "No owner verdict entered yet."
    painter.drawText(
        QRectF(12, y, w - 24, 80),
        Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
        verdict,
    )
    y += 100
    painter.setPen(MUTED)
    painter.setFont(QFont("Inter", 9))
    painter.drawText(
        QRectF(12, y, w - 24, 60),
        Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
        "This memo is an immutable snapshot. Later edits mark runs stale but do not change this file. "
        "Sources and scenario rationale are recorded with the dossier. Not a lending approval.",
    )
    footer(4)

    painter.end()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest
