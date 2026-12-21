"""A4 PDF Research Dossier generator using PySide6 QPdfWriter + QPainter (100% offline)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from vanguard.application.financials import FinancialsView
from vanguard.domain.engine.registry import FORMULA_REGISTRY


@dataclass(frozen=True)
class DossierRenderInput:
    title: str
    author: str
    coverage_date: str
    thesis: str
    limitations: str
    conclusion: str
    view_label: str  # Defaults to "No view"; owner-selected only
    status_label: str  # "Draft" | "Snapshot"
    is_demo: bool
    evidence_notes: list[dict[str, str]]
    view: FinancialsView


# Private Bank Direction A print palette (clean white paper, burgundy/brass accents, grayscale-safe)
INK = QColor("#161A20")
MUTED = QColor("#5A616C")
BURGUNDY = QColor("#781D35")
BRASS = QColor("#C9A24D")
GREEN = QColor("#177653")
ADVERSE = QColor("#B94B50")
RULE = QColor("#D5CDBE")
HEADER_BG = QColor("#F5EFE2")
ZEBRA_BG = QColor("#FAF7F1")


def _fmt_num(val: Decimal | None, unit: str = "") -> str:
    if val is None:
        return "—"
    if unit == "%":
        return f"{val:.2f}%"
    if unit == "x":
        return f"{val:.2f}x"
    return f"{val:,.0f}"


def _draw_footer(
    p: QPainter, w: float, h: float, page_no: int, total_pages: int, doc_meta: str
) -> None:
    p.save()
    p.setPen(QPen(RULE, 1))
    p.drawLine(0, int(h - 46), int(w), int(h - 46))
    p.setFont(QFont("Inter", 8))
    p.setPen(MUTED)
    p.drawText(
        QRectF(0, h - 40, w * 0.82, 26),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        doc_meta,
    )
    p.drawText(
        QRectF(w * 0.82, h - 40, w * 0.18, 26),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        f"Page {page_no} of {total_pages}",
    )
    p.restore()


def _draw_header(p: QPainter, w: float, is_demo: bool, status_label: str) -> float:
    p.save()
    # Burgundy header stripe
    p.fillRect(QRectF(0, 0, w, 6), BURGUNDY)
    p.fillRect(QRectF(0, 6, w, 2), BRASS)
    p.setFont(QFont("Libre Baskerville", 13, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(QRectF(0, 14, w * 0.65, 24), Qt.AlignmentFlag.AlignLeft, "VANGUARD OS")
    p.setFont(QFont("Inter", 8))
    p.setPen(MUTED)
    p.drawText(
        QRectF(0, 38, w * 0.65, 16),
        Qt.AlignmentFlag.AlignLeft,
        "Financial Research Workstation · Private Bank Dossier",
    )

    badge_text = f"{'SAMPLE MODE · ' if is_demo else ''}{status_label.upper()}"
    badge_bg = QColor("#F3E8CC") if is_demo else HEADER_BG
    p.fillRect(QRectF(w - 268, 16, 268, 26), badge_bg)
    p.setPen(QPen(BRASS if is_demo else RULE, 1))
    p.drawRect(QRectF(w - 268, 16, 268, 26))
    p.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(w - 268, 16, 268, 26),
        Qt.AlignmentFlag.AlignCenter,
        badge_text,
    )
    p.setPen(QPen(RULE, 1))
    p.drawLine(0, 60, int(w), 60)
    p.restore()
    return 72.0


def render_dossier_pdf(output_path: Path, data: DossierRenderInput) -> Path:
    """Render an A4 3-page institutional Research Dossier PDF offline."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(output_path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(150)
    writer.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter)
    writer.setTitle(data.title)
    writer.setCreator("VANGUARD OS 0.3.0")

    p = QPainter(writer)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    rect = p.viewport()
    w = float(rect.width())
    h = float(rect.height())
    total_pages = 3
    v = data.view
    footer_meta = (
        f"{v.issuer.code} · Registry v{v.registry_version} · "
        f"As of {data.coverage_date} · Offline workstation export (AI-assisted development)"
    )

    # ================= PAGE 1: COVER & EXECUTIVE SUMMARY =================
    y = _draw_header(p, w, data.is_demo, data.status_label)

    p.setFont(QFont("Libre Baskerville", 14, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(
        QRectF(0, y, w, 46), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, data.title
    )
    y += 48

    p.setFont(QFont("Inter", 11))
    p.setPen(MUTED)
    p.drawText(
        QRectF(0, y, w, 30),
        Qt.AlignmentFlag.AlignLeft,
        f"{v.issuer.legal_name_en} ({v.issuer.code})  ·  {v.issuer.sector}  ·  {v.issuer.domicile}",
    )
    y += 34

    # Metadata summary grid
    p.fillRect(QRectF(0, y, w, 74), HEADER_BG)
    p.setPen(QPen(RULE, 1))
    p.drawRect(QRectF(0, y, w, 74))
    meta_items = [
        ("Author", data.author or "Owner"),
        ("Coverage Date", data.coverage_date),
        ("Currency / Basis", f"{v.currency} ({v.mode.title()})"),
        ("Owner View", data.view_label or "No view"),
    ]
    col_w = w / 4.0
    for idx, (lbl, val_txt) in enumerate(meta_items):
        cx = idx * col_w + 12
        p.setFont(QFont("Inter", 8))
        p.setPen(MUTED)
        p.drawText(QRectF(cx, y + 10, col_w - 20, 18), Qt.AlignmentFlag.AlignLeft, lbl.upper())
        p.setFont(QFont("Inter", 10, QFont.Weight.Bold))
        p.setPen(BURGUNDY if idx == 3 else INK)
        p.drawText(QRectF(cx, y + 32, col_w - 20, 30), Qt.AlignmentFlag.AlignLeft, val_txt)
    y += 94

    # Headline KPI strip (latest period)
    latest_pe = v.period_ends[-1] if v.period_ends else "—"
    p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(QRectF(0, y, w, 20), Qt.AlignmentFlag.AlignLeft, f"HEADLINE METRICS ({latest_pe})")
    y += 24
    kpi_ids = [
        "FS.GROSS_MARGIN",
        "FS.NET_MARGIN",
        "FS.ROE",
        "FS.CURRENT_RATIO",
        "FS.DEBT_TO_EQUITY",
    ]
    kw = w / len(kpi_ids)
    for idx, mid in enumerate(kpi_ids):
        m = v.latest_metrics.get(mid)
        entry = FORMULA_REGISTRY[mid]
        kx = idx * kw
        p.fillRect(QRectF(kx, y, kw - 6, 62), ZEBRA_BG)
        p.setPen(QPen(RULE, 1))
        p.drawRect(QRectF(kx, y, kw - 6, 62))
        p.setFont(QFont("Inter", 7))
        p.setPen(MUTED)
        p.drawText(QRectF(kx + 8, y + 8, kw - 18, 16), Qt.AlignmentFlag.AlignLeft, entry.name_en)
        p.setFont(QFont("JetBrains Mono", 11, QFont.Weight.Bold))
        p.setPen(INK)
        val_disp = m.format_display() if m else "N/A"
        p.drawText(QRectF(kx + 8, y + 26, kw - 18, 26), Qt.AlignmentFlag.AlignLeft, val_disp)
    y += 84

    def _draw_section(title: str, body: str, max_h: float) -> None:
        nonlocal y
        p.setFont(QFont("Libre Baskerville", 11, QFont.Weight.Bold))
        p.setPen(BURGUNDY)
        p.drawText(QRectF(0, y, w, 30), Qt.AlignmentFlag.AlignLeft, title)
        y += 30
        p.setPen(QPen(BRASS, 1.5))
        p.drawLine(0, int(y - 2), 90, int(y - 2))
        y += 6
        p.setFont(QFont("Inter", 9))
        p.setPen(INK)
        text_rect = QRectF(0, y, w, max_h)
        p.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            body.strip() or "—",
        )
        y += max_h + 16

    _draw_section("1. Executive Thesis", data.thesis, 180)
    _draw_section("2. Limitations, Warnings & Data Quality", data.limitations, 145)
    _draw_section(
        "3. Owner Conclusion & View Disclosure",
        f"Owner view: {data.view_label}\n\n{data.conclusion}",
        155,
    )

    _draw_footer(p, w, h, 1, total_pages, footer_meta)

    # ================= PAGE 2: HISTORICAL STATEMENTS & RATIOS =================
    writer.newPage()
    y = _draw_header(p, w, data.is_demo, data.status_label)

    p.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(0, y, w, 30),
        Qt.AlignmentFlag.AlignLeft,
        f"4. Historical Financial Statements ({v.currency})",
    )
    y += 34

    periods = v.period_ends[-4:]
    label_w = w * 0.44
    num_w = (w - label_w) / max(len(periods), 1)
    row_h = 20.0

    # Header row
    p.fillRect(QRectF(0, y, w, row_h + 4), HEADER_BG)
    p.setPen(QPen(RULE, 1))
    p.drawRect(QRectF(0, y, w, row_h + 4))
    p.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(QRectF(8, y, label_w - 12, row_h + 4), Qt.AlignmentFlag.AlignVCenter, "Line Item")
    for idx, pe in enumerate(periods):
        p.drawText(
            QRectF(label_w + idx * num_w, y, num_w - 8, row_h + 4),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            pe,
        )
    y += row_h + 4

    key_accts = {
        "revenue",
        "cogs",
        "gross_profit",
        "opex",
        "ebit",
        "net_income",
        "cash",
        "receivables",
        "inventory",
        "current_assets",
        "total_assets",
        "current_liabilities",
        "total_liabilities",
        "equity",
        "cfo",
        "cfi",
        "net_change_cash",
    }
    stmt_rows = [r for r in v.statement_rows if r.account_id in key_accts]
    for r_idx, srow in enumerate(stmt_rows):
        if r_idx % 2 == 1:
            p.fillRect(QRectF(0, y, w, row_h), ZEBRA_BG)
        p.setFont(QFont("Inter", 8, QFont.Weight.Bold if srow.is_total else QFont.Weight.Normal))
        p.setPen(INK)
        p.drawText(QRectF(8, y, label_w - 12, row_h), Qt.AlignmentFlag.AlignVCenter, srow.label_en)
        p.setFont(
            QFont("JetBrains Mono", 8, QFont.Weight.Bold if srow.is_total else QFont.Weight.Normal)
        )
        for idx, pe in enumerate(periods):
            val = srow.values_by_period.get(pe)
            txt = (
                _fmt_num(val)
                if val is not None
                else (srow.states_by_period[pe].value if pe in srow.states_by_period else "Missing")
            )
            p.setPen(INK if val is not None else MUTED)
            p.drawText(
                QRectF(label_w + idx * num_w, y, num_w - 8, row_h),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                txt,
            )
        p.setPen(QPen(RULE, 0.5))
        p.drawLine(0, int(y + row_h), int(w), int(y + row_h))
        y += row_h

    y += 22
    p.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(0, y, w, 30),
        Qt.AlignmentFlag.AlignLeft,
        f"5. Key Ratios & Analytical Metrics (Registry v{v.registry_version})",
    )
    y += 34

    # Ratio table header
    r_label_w = w * 0.36
    r_stat_w = w * 0.14
    r_num_w = (w - r_label_w - r_stat_w) / max(len(periods), 1)
    p.fillRect(QRectF(0, y, w, row_h + 4), HEADER_BG)
    p.setPen(QPen(RULE, 1))
    p.drawRect(QRectF(0, y, w, row_h + 4))
    p.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(QRectF(8, y, r_label_w - 10, row_h + 4), Qt.AlignmentFlag.AlignVCenter, "Metric")
    for idx, pe in enumerate(periods):
        p.drawText(
            QRectF(r_label_w + idx * r_num_w, y, r_num_w - 8, row_h + 4),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            pe,
        )
    p.drawText(
        QRectF(w - r_stat_w, y, r_stat_w - 8, row_h + 4),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        "Latest Status",
    )
    y += row_h + 4

    for m_idx, (mid, entry) in enumerate(FORMULA_REGISTRY.items()):
        if m_idx % 2 == 1:
            p.fillRect(QRectF(0, y, w, row_h), ZEBRA_BG)
        p.setFont(QFont("Inter", 8))
        p.setPen(INK)
        p.drawText(
            QRectF(8, y, r_label_w - 10, row_h), Qt.AlignmentFlag.AlignVCenter, entry.name_en
        )
        p.setFont(QFont("JetBrains Mono", 8))
        for idx, pe in enumerate(periods):
            m = v.metrics_by_period.get(pe, {}).get(mid)
            txt = m.format_display() if m else "N/A"
            p.setPen(INK if (m and m.value is not None) else MUTED)
            p.drawText(
                QRectF(r_label_w + idx * r_num_w, y, r_num_w - 8, row_h),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                txt,
            )
        lm = v.latest_metrics.get(mid)
        st = lm.status.value if lm else "N/A"
        p.setFont(QFont("Inter", 7, QFont.Weight.Bold))
        p.setPen(GREEN if st == "Ready" else (ADVERSE if st == "Blocked" else MUTED))
        p.drawText(
            QRectF(w - r_stat_w, y, r_stat_w - 8, row_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            st,
        )
        p.setPen(QPen(RULE, 0.5))
        p.drawLine(0, int(y + row_h), int(w), int(y + row_h))
        y += row_h

    _draw_footer(p, w, h, 2, total_pages, footer_meta)

    # ================= PAGE 3: VECTOR CHARTS & EVIDENCE APPENDIX =================
    writer.newPage()
    y = _draw_header(p, w, data.is_demo, data.status_label)

    p.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(0, y, w, 30), Qt.AlignmentFlag.AlignLeft, "6. Visual Performance & Cash Conversion"
    )
    y += 30

    # Vector Grouped Bar Chart: Revenue vs Net Income vs Operating Cash Flow
    chart_h = 220.0
    p.fillRect(QRectF(0, y, w, chart_h), ZEBRA_BG)
    p.setPen(QPen(RULE, 1))
    p.drawRect(QRectF(0, y, w, chart_h))

    p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(
        QRectF(14, y + 8, w - 28, 20),
        Qt.AlignmentFlag.AlignLeft,
        f"Revenue, EBIT, Net Income & Operating Cash Flow ({v.currency})",
    )

    series_colors = [BURGUNDY, BRASS, GREEN, QColor("#3A5A78")]
    max_val = Decimal(1)
    for s in v.trend_chart.series:
        for _lbl, pt, _ref in s.points:
            if pt is not None and abs(pt) > max_val:
                max_val = abs(pt)

    plot_x = 56.0
    plot_y = y + 38.0
    plot_w = w - 80.0
    plot_h = chart_h - 86.0
    base_y = plot_y + plot_h
    p.setPen(QPen(RULE, 1))
    p.drawLine(int(plot_x), int(base_y), int(plot_x + plot_w), int(base_y))

    x_labels = [pt[0] for pt in v.trend_chart.series[0].points] if v.trend_chart.series else []
    n_periods = max(len(x_labels), 1)
    grp_w = plot_w / n_periods
    n_ser = len(v.trend_chart.series)
    bar_w = min(22.0, (grp_w - 24.0) / max(n_ser, 1))

    for p_idx, pe in enumerate(x_labels):
        gx = plot_x + p_idx * grp_w + 14.0
        for s_idx, ser in enumerate(v.trend_chart.series):
            pt = ser.points[p_idx][1] if p_idx < len(ser.points) else None
            if pt is None:
                continue  # Missing is a gap, never zero
            bh = float(abs(pt) / max_val) * (plot_h - 14.0)
            bx = gx + s_idx * (bar_w + 3.0)
            p.fillRect(
                QRectF(bx, base_y - bh, bar_w, bh), series_colors[s_idx % len(series_colors)]
            )
        p.setFont(QFont("JetBrains Mono", 8))
        p.setPen(INK)
        p.drawText(QRectF(gx, base_y + 4, grp_w - 16, 18), Qt.AlignmentFlag.AlignCenter, pe)

    # Legend
    lx = 14.0
    ly = y + chart_h - 22.0
    for s_idx, ser in enumerate(v.trend_chart.series):
        p.fillRect(QRectF(lx, ly + 3, 10, 10), series_colors[s_idx % len(series_colors)])
        p.setFont(QFont("Inter", 8))
        p.setPen(INK)
        p.drawText(QRectF(lx + 14, ly, 210, 18), Qt.AlignmentFlag.AlignLeft, ser.name)
        lx += 205.0
    y += chart_h + 26

    # Profit-to-Cash Bridge Summary Table
    p.setFont(QFont("Libre Baskerville", 11, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(0, y, w, 30),
        Qt.AlignmentFlag.AlignLeft,
        f"7. Profit-to-Cash & Working-Capital Bridges ({latest_pe})",
    )
    y += 26

    for b_idx, step in enumerate(v.profit_to_cash_bridge):
        if b_idx % 2 == 1:
            p.fillRect(QRectF(0, y, w, 20), ZEBRA_BG)
        p.setFont(QFont("Inter", 8, QFont.Weight.Bold if step.is_total else QFont.Weight.Normal))
        p.setPen(INK)
        p.drawText(QRectF(8, y, w * 0.65, 20), Qt.AlignmentFlag.AlignVCenter, step.label)
        p.setFont(
            QFont("JetBrains Mono", 8, QFont.Weight.Bold if step.is_total else QFont.Weight.Normal)
        )
        col = GREEN if (step.value is not None and step.value >= 0) else ADVERSE
        p.setPen(col if step.value is not None else MUTED)
        p.drawText(
            QRectF(w * 0.65, y, w * 0.35 - 8, 20),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            _fmt_num(step.value),
        )
        y += 20
    y += 22

    # Evidence Appendix
    p.setFont(QFont("Libre Baskerville", 12, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(
        QRectF(0, y, w, 30), Qt.AlignmentFlag.AlignLeft, "8. Evidence Appendix & Source Provenance"
    )
    y += 34

    p.fillRect(QRectF(0, y, w, 30), HEADER_BG)
    p.setPen(QPen(RULE, 1))
    p.drawRect(QRectF(0, y, w, 30))
    p.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(QRectF(8, y, w * 0.42, 22), Qt.AlignmentFlag.AlignVCenter, "Source Document")
    p.drawText(QRectF(w * 0.42, y, w * 0.36, 22), Qt.AlignmentFlag.AlignVCenter, "SHA-256 Digest")
    p.drawText(
        QRectF(w * 0.78, y, w * 0.22 - 8, 22),
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        "Period",
    )
    y += 22

    for s_idx, src in enumerate(list(v.sources_by_id.values())[:10]):
        if s_idx % 2 == 1:
            p.fillRect(QRectF(0, y, w, 20), ZEBRA_BG)
        p.setFont(QFont("Inter", 8))
        p.setPen(INK)
        p.drawText(QRectF(8, y, w * 0.42 - 8, 20), Qt.AlignmentFlag.AlignVCenter, src.original_name)
        p.setFont(QFont("JetBrains Mono", 7))
        p.setPen(MUTED)
        p.drawText(
            QRectF(w * 0.42, y, w * 0.36 - 8, 20),
            Qt.AlignmentFlag.AlignVCenter,
            src.sha256[:32] + "...",
        )
        p.drawText(
            QRectF(w * 0.78, y, w * 0.22 - 8, 20),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            src.period_label or "—",
        )
        y += 20

    y += 18
    p.setFont(QFont("Inter", 8))
    p.setPen(MUTED)
    p.drawText(
        QRectF(0, y, w, 96),
        Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
        "Model & Calculation Disclosure: All figures above were computed offline by VANGUARD OS "
        f"Formula Registry v{v.registry_version} using exact Decimal arithmetic over revisions "
        f"{', '.join(v.revision_ids)}. Software built with AI-assisted development; analytical thesis "
        "and view label are solely authored by the workstation owner.",
    )

    _draw_footer(p, w, h, 3, total_pages, footer_meta)
    p.end()
    return output_path


def verify_pdf_with_qt(pdf_path: Path) -> tuple[bool, int, str]:
    """Verify PDF opens cleanly via PySide6.QtPdf.QPdfDocument and extract page count & sample text."""
    from PySide6.QtPdf import QPdfDocument

    doc = QPdfDocument()
    err = doc.load(str(pdf_path))
    if err != QPdfDocument.Error.None_:
        return False, 0, f"QPdfDocument load error: {err}"
    pages = doc.pageCount()
    text = doc.getAllText(0).text() if pages > 0 else ""
    doc.close()
    return pages > 0, pages, text
