"""Regression: credit memo PDF must lay text down the page (Level 04 resolution lesson).

Omitting writer.setResolution(150) squashes all text into a thin strip under the header.
pdftotext still extracts words, so only geometry/pixel checks catch it.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application.credit import build_credit_workspace
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.credit_pdf import write_credit_memo_pdf
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo

pytestmark = pytest.mark.skipif(
    shutil.which("pdftotext") is None or shutil.which("pdftoppm") is None,
    reason="poppler-utils (pdftotext/pdftoppm) not installed",
)

A4_HEIGHT_PT = 842.0
MIN_LOWEST_WORD_PT = 110.0


def _credit_memo(tmp_path: Path) -> Path:
    if QApplication.instance() is None:
        QApplication([])
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    conn = connect(ws.db_path, create=False)
    try:
        corp = next(i for i in companies_repo.list_issuers(conn) if i.code == "DEMO-CORP")
        bundle = build_credit_workspace(conn, corp.id)
    finally:
        conn.close()
    pdf = tmp_path / "credit_memo.pdf"
    write_credit_memo_pdf(pdf, bundle, owner_verdict="Layout test verdict.")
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


def test_credit_memo_pdf_text_spreads_down_each_page(tmp_path: Path) -> None:
    pdf = _credit_memo(tmp_path)
    for page in range(1, 5):
        words = _page_words(pdf, page)
        assert words, f"page {page} has no text"
        lowest = max(y2 for _y1, y2 in words)
        assert lowest > MIN_LOWEST_WORD_PT, (
            f"page {page}: lowest text ends at {lowest:.1f} pt; text is squashed into the top band"
        )
        bands = {round(y1) for y1, _y2 in words}
        assert len(bands) >= 5, f"page {page}: only {len(bands)} distinct text lines"


def test_credit_memo_pdf_render_has_ink_below_header_band(tmp_path: Path) -> None:
    pdf = _credit_memo(tmp_path)
    dpi = 72
    for page in range(1, 5):
        prefix = tmp_path / f"credit_render_{page}"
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
        pgm = next(tmp_path.glob(f"credit_render_{page}*.pgm"))
        data = pgm.read_bytes()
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


def _word_boxes(pdf: Path, page: int) -> tuple[float, list[tuple[float, float, float, float, str]]]:
    out = subprocess.run(
        ["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    width = float(re.search(r'<page width="([0-9.]+)"', out).group(1))  # type: ignore[union-attr]
    boxes = [
        (float(a), float(b), float(c), float(d), text)
        for a, b, c, d, text in re.findall(
            r'<word xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">'
            r"(.*?)</word>",
            out,
        )
    ]
    return width, boxes


def _overlap(
    a: tuple[float, float, float, float, str], b: tuple[float, float, float, float, str]
) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_credit_memo_pdf_header_subtitle_does_not_overlap_wordmark(tmp_path: Path) -> None:
    pdf = _credit_memo(tmp_path)
    for page in range(1, 5):
        _width, boxes = _word_boxes(pdf, page)
        header = [b for b in boxes if b[1] < 70.0]
        mark = [b for b in header if b[4] in {"VANGUARD", "OS"}]
        subtitle = [b for b in header if b not in mark]
        assert len(mark) == 2, f"page {page}: wordmark not found in header"
        assert subtitle, f"page {page}: section subtitle not found in header"
        for m in mark:
            for s in subtitle:
                assert not _overlap(m, s), (
                    f"page {page}: subtitle word {s[4]!r} overlaps wordmark {m[4]!r}"
                )
        mark_right = max(m[2] for m in mark)
        assert min(s[0] for s in subtitle) > mark_right + 8.0, (
            f"page {page}: subtitle starts too close to the wordmark"
        )


def test_credit_memo_pdf_hypothetical_on_every_page(tmp_path: Path) -> None:
    pdf = _credit_memo(tmp_path)
    for page in range(1, 5):
        page_text = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        flat = " ".join(page_text.split()).upper()
        assert "HYPOTHETICAL" in flat, f"page {page} missing HYPOTHETICAL label"
