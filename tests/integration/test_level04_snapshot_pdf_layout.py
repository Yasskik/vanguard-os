"""Regression: the valuation snapshot PDF must lay text out down the page, not squash it.

The Level 04 snapshot writer originally never called ``setResolution(150)``. Qt's default
1200 dpi made painter coordinates (laid out for 150 dpi) 8x smaller than the font sizes,
and every text rectangle clipped its glyphs into a thin strip under the header rule.
``pdftotext`` still extracted the words, so only geometry/pixel checks catch it.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application.valuation import run_corporate_valuation
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.infrastructure.valuation_pdf import write_valuation_snapshot_pdf

pytestmark = pytest.mark.skipif(
    shutil.which("pdftotext") is None or shutil.which("pdftoppm") is None,
    reason="poppler-utils (pdftotext/pdftoppm) not installed",
)

A4_HEIGHT_PT = 842.0
# Squashed output kept every word above ~85 pt; correct pages reach >= ~139 pt.
MIN_LOWEST_WORD_PT = 110.0


def _snapshot(tmp_path: Path) -> Path:
    if QApplication.instance() is None:
        QApplication([])
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    conn = connect(ws.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
        vb = run_corporate_valuation(conn, corp.id, use_demo_defaults=True)
    finally:
        conn.close()
    pdf = tmp_path / "snapshot.pdf"
    write_valuation_snapshot_pdf(pdf, vb, title="DEMO-CORP Valuation Snapshot")
    return pdf


def _page_words(pdf: Path, page: int) -> list[tuple[float, float]]:
    out = subprocess.run(
        ["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [
        (float(a), float(b)) for a, b in re.findall(r'yMin="([0-9.]+)"[^>]*yMax="([0-9.]+)"', out)
    ]


def test_snapshot_pdf_text_spreads_down_each_page(tmp_path: Path) -> None:
    pdf = _snapshot(tmp_path)
    for page in range(1, 5):
        words = _page_words(pdf, page)
        assert words, f"page {page} has no text"
        lowest = max(y2 for _y1, y2 in words)
        assert lowest > MIN_LOWEST_WORD_PT, (
            f"page {page}: lowest text ends at {lowest:.1f} pt; text is squashed into the top band"
        )
        # Lines must occupy several distinct vertical positions, not overlap in one strip.
        bands = {round(y1) for y1, _y2 in words}
        assert len(bands) >= 5, f"page {page}: only {len(bands)} distinct text lines"


def test_snapshot_pdf_render_has_ink_below_header_band(tmp_path: Path) -> None:
    """Pixel check on rendered pages: visible dark text well below the top 100 pt."""
    pdf = _snapshot(tmp_path)
    dpi = 72
    for page in range(1, 5):
        prefix = tmp_path / f"render_{page}"
        subprocess.run(
            [
                "pdftoppm",
                "-gray",
                "-r",
                str(dpi),
                "-f",
                str(page),
                "-l",
                str(page),
                str(pdf),
                str(prefix),
            ],
            check=True,
            capture_output=True,
        )
        pgm = next(tmp_path.glob(f"render_{page}*.pgm"))
        data = pgm.read_bytes()
        # Parse binary PGM (P5) header: magic, width, height, maxval.
        parts = data.split(maxsplit=4)
        assert parts[0] == b"P5"
        width, height = int(parts[1]), int(parts[2])
        pixels = parts[4]
        top_band = int(100 * dpi / 72)
        bottom_limit = int((A4_HEIGHT_PT - 20) * dpi / 72)
        dark_below = sum(
            1
            for y in range(top_band, min(bottom_limit, height))
            for x in range(width)
            if pixels[y * width + x] < 128
        )
        assert dark_below > 200, (
            f"page {page}: only {dark_below} dark pixels below 100 pt; page looks blank/squashed"
        )
