"""A4 PDF snapshot for forecast / valuation model runs (immutable evidence)."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen
from PySide6.QtWidgets import QApplication

from vanguard.application.valuation import ValuationBundle
from vanguard.domain.engine.results import MetricStatus


def _scenario_text(name: str, kind: str) -> str:
    """'Base' when the scenario name equals its kind; otherwise 'Upside (Bull)'."""
    if name.strip().casefold() == kind.strip().casefold():
        return name
    return f"{name} ({kind})"


INK = QColor("#161A20")
MUTED = QColor("#5A616C")
BURGUNDY = QColor("#781D35")
BRASS = QColor("#C9A24D")
RULE = QColor("#D5CDBE")
HEADER_BG = QColor("#F5EFE2")
PAPER = QColor("#FFFFFF")


def _load_fonts() -> None:
    """Register bundled Private Bank fonts for PDF paint."""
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


def write_valuation_snapshot_pdf(path: Path, bundle: ValuationBundle, *, title: str = "") -> str:
    """Write a multi-page A4 snapshot; returns sha256 hex of the file."""
    _ensure_app()
    _load_fonts()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    # 150 dpi so painter coordinates (laid out for 150 dpi, as in pdf_report.py) match
    # the font point sizes. Qt's default is 1200 dpi, which squashes all text into a
    # thin clipped strip at the top of every page.
    writer.setResolution(150)
    writer.setPageMargins(QMarginsF(16, 14, 16, 14), QPageLayout.Unit.Millimeter)
    writer.setTitle(title or "VANGUARD OS Valuation Snapshot")
    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    try:
        _page_cover(painter, writer, bundle, title)
        writer.newPage()
        _page_forecast(painter, writer, bundle)
        writer.newPage()
        _page_valuation(painter, writer, bundle)
        writer.newPage()
        _page_sensitivity(painter, writer, bundle)
    finally:
        painter.end()

    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _size(p: QPainter) -> tuple[float, float]:
    r = p.viewport()
    return float(r.width()), float(r.height())


def _banner(p: QPainter, w: float, heading: str) -> float:
    p.fillRect(QRectF(0, 0, w, 6), BURGUNDY)
    p.fillRect(QRectF(0, 6, w, 2), BRASS)
    p.setFont(QFont("Libre Baskerville", 14, QFont.Weight.Bold))
    p.setPen(BURGUNDY)
    p.drawText(QRectF(0, 16, w, 28), Qt.AlignmentFlag.AlignLeft, "VANGUARD OS")
    p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
    p.setPen(INK)
    p.drawText(QRectF(0, 46, w, 22), Qt.AlignmentFlag.AlignLeft, heading)
    p.setPen(QPen(BRASS, 1.5))
    p.drawLine(0, 74, int(w), 74)
    return 90.0


def _page_cover(p: QPainter, _w: QPdfWriter, b: ValuationBundle, title: str) -> None:
    width, height = _size(p)
    p.fillRect(QRectF(0, 0, width, height), PAPER)
    y = _banner(p, width, title or "Corporate Valuation Snapshot")
    p.setFont(QFont("Inter", 10))
    p.setPen(INK)
    lines = [
        f"Scenario: {_scenario_text(b.forecast.scenario.name, b.forecast.scenario.kind)}",
        f"Scenario revision: {b.forecast.revision.revision_no}  ·  {b.forecast.revision.id}",
        f"Forecast run: {b.forecast.forecast_run_id}  ·  status {b.forecast.result.status.value}",
        f"Valuation run: {b.valuation_run_id}  ·  status {b.result.status.value}",
        f"Currency: {b.result.currency}",
        f"WACC: {_fmt(b.result.wacc, 4)} (owner-entered; never computed)",
        f"Terminal growth: {_fmt(b.result.growth, 4)}",
        f"Enterprise value: {_fmt(b.result.enterprise_value)}",
        f"Equity value: {_fmt(b.result.equity_value)}",
        f"Value per share: {_fmt(b.result.value_per_share)}",
        f"Input hash: {b.result.input_hash[:24]}…",
        "",
        "Disclaimer: Forecasts and valuations are assumptions, not facts. No Buy/Hold/Sell.",
    ]
    for line in lines:
        p.drawText(QRectF(0, y, width, 22), Qt.AlignmentFlag.AlignLeft, line)
        y += 24


def _page_forecast(p: QPainter, _w: QPdfWriter, b: ValuationBundle) -> None:
    width, height = _size(p)
    p.fillRect(QRectF(0, 0, width, height), PAPER)
    y = _banner(p, width, "Forecast — three statements (selected lines)")
    headers = ["Year", "Revenue", "EBIT", "NI", "Cash", "FCFF", "Status"]
    col_w = width / len(headers)
    p.fillRect(QRectF(0, y, width, 22), HEADER_BG)
    p.setFont(QFont("Inter", 8, QFont.Weight.Bold))
    p.setPen(INK)
    for i, h in enumerate(headers):
        p.drawText(
            QRectF(i * col_w, y, col_w, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            h,
        )
    y += 24
    p.setFont(QFont("JetBrains Mono", 8))
    for yr in b.forecast.result.years:
        vals = [
            yr.year,
            _fmt(yr.revenue),
            _fmt(yr.ebit),
            _fmt(yr.net_income),
            _fmt(yr.cash),
            _fmt(yr.fcff),
            yr.status.value,
        ]
        for i, v in enumerate(vals):
            p.drawText(
                QRectF(i * col_w, y, col_w, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                v,
            )
        y += 18
        if y > height - 80:
            break
    y += 16
    p.setFont(QFont("Inter", 9))
    p.setPen(MUTED)
    for warn in b.forecast.result.warnings:
        p.drawText(QRectF(0, y, width, 18), Qt.AlignmentFlag.AlignLeft, f"Warning: {warn}")
        y += 18


def _page_valuation(p: QPainter, _w: QPdfWriter, b: ValuationBundle) -> None:
    width, height = _size(p)
    p.fillRect(QRectF(0, 0, width, height), PAPER)
    y = _banner(p, width, "DCF Valuation & Equity Bridge")
    r = b.result
    p.setFont(QFont("Inter", 10))
    p.setPen(INK)
    lines = [
        f"Status: {r.status.value}",
        (
            f"Gordon TV: {_fmt(r.gordon_tv.value if r.gordon_tv else None)} "
            f"({r.gordon_tv.status.value if r.gordon_tv else 'n/a'})"
        ),
        f"Exit-multiple TV (separate): {_fmt(r.exit_tv.value if r.exit_tv else None)}",
        f"PV of terminal value: {_fmt(r.pv_tv)}",
        f"Enterprise value: {_fmt(r.enterprise_value)}",
    ]
    for line in lines:
        p.drawText(QRectF(0, y, width, 20), Qt.AlignmentFlag.AlignLeft, line)
        y += 22
    y += 8
    p.setFont(QFont("Inter", 10, QFont.Weight.Bold))
    p.drawText(QRectF(0, y, width, 20), Qt.AlignmentFlag.AlignLeft, "Bridge")
    y += 22
    p.setFont(QFont("JetBrains Mono", 9))
    for it in r.bridge_items:
        p.drawText(
            QRectF(0, y, width, 18),
            Qt.AlignmentFlag.AlignLeft,
            f"{it.label}: {_fmt(it.amount)}  [{it.source}]",
        )
        y += 18
    y += 10
    p.setFont(QFont("Inter", 10))
    p.drawText(
        QRectF(0, y, width, 20),
        Qt.AlignmentFlag.AlignLeft,
        f"Equity value: {_fmt(r.equity_value)}",
    )
    y += 22
    p.drawText(
        QRectF(0, y, width, 20),
        Qt.AlignmentFlag.AlignLeft,
        f"Shares: {_fmt(r.shares.shares, 4)} as of {r.shares.as_of} → VPS {_fmt(r.value_per_share)}",
    )
    y += 22
    if r.price and r.price.price is not None:
        p.drawText(
            QRectF(0, y, width, 60),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            (
                f"Price ref: {_fmt(r.price.price)} as of {r.price.as_of} "
                f"({r.price_status.value}); upside/downside {_fmt(r.price_comparison, 4)} "
                "(comparison only — not a recommendation)"
            ),
        )
        y += 64
    else:
        p.drawText(QRectF(0, y, width, 20), Qt.AlignmentFlag.AlignLeft, "Price reference: N/A")
        y += 22
    p.setPen(MUTED)
    for warn in r.warnings:
        p.drawText(QRectF(0, y, width, 18), Qt.AlignmentFlag.AlignLeft, f"Warning: {warn}")
        y += 16
        if y > height - 40:
            break


def _page_sensitivity(p: QPainter, _w: QPdfWriter, b: ValuationBundle) -> None:
    width, height = _size(p)
    p.fillRect(QRectF(0, 0, width, height), PAPER)
    y = _banner(p, width, "Sensitivity heatmap (WACC × g) — value per share")
    hm = b.heatmap
    p.setFont(QFont("JetBrains Mono", 7))
    p.setPen(INK)
    col0 = 70.0
    cell_w = max(50.0, (width - col0) / max(1, len(hm.cols_growth)))
    p.drawText(QRectF(0, y, col0, 16), Qt.AlignmentFlag.AlignLeft, "WACC\\g")
    for i, g in enumerate(hm.cols_growth):
        p.drawText(
            QRectF(col0 + i * cell_w, y, cell_w, 16),
            Qt.AlignmentFlag.AlignLeft,
            f"{_fmt(g, 3)}",
        )
    y += 18
    idx = 0
    for wacc in hm.rows_wacc:
        p.drawText(QRectF(0, y, col0, 16), Qt.AlignmentFlag.AlignLeft, f"{_fmt(wacc, 3)}")
        for gi in range(len(hm.cols_growth)):
            cell = hm.cells[idx]
            idx += 1
            txt = (
                "N/A" if cell.status is MetricStatus.NA or cell.value is None else _fmt(cell.value)
            )
            p.drawText(
                QRectF(col0 + gi * cell_w, y, cell_w, 16),
                Qt.AlignmentFlag.AlignLeft,
                txt,
            )
        y += 16
    y += 20
    p.setFont(QFont("Inter", 9))
    p.setPen(MUTED)
    p.drawText(
        QRectF(0, y, width, 36),
        Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
        "Invalid cells (WACC ≤ g or blocked) are labelled N/A — never interpolated.",
    )
