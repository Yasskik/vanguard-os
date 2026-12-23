"""Safe CSV export of mapped facts with original source references."""

from __future__ import annotations

import csv
import hashlib
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from vanguard.domain.engine.results import MetricResult, StatementRow
from vanguard.domain.facts import FactRecord, SourceDocumentMeta

_FORMULA_PREFIXES = ("=", "+", "-", "@")


def _safe_text_cell(value: str) -> str:
    """Guard against spreadsheet formula injection on text fields."""
    if value.lstrip().startswith(_FORMULA_PREFIXES) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def safe_report_stem(value: str) -> str:
    """A portable, single-component filename for user-entered identifiers."""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value) and ".." not in value:
        return value
    clean = re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_")[:48] or "issuer"
    return clean + "_" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def new_report_directory(workspace_dir: Path, label: str) -> Path:
    """Reserve a unique private report folder; do not overwrite a saved version."""
    reports = workspace_dir / "reports"
    if any(part.is_symlink() for part in (reports, *reports.parents)):
        raise ValueError("symlinked report directory rejected")
    reports.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=safe_report_stem(label) + "-", dir=reports))


def safe_csv_value(value: str) -> str:
    """Keep exact signed numeric strings; guard other spreadsheet text."""
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        return value
    return _safe_text_cell(value)


def make_workbook_text_literal(workbook: Any) -> None:
    for sheet in workbook.worksheets:
        for cells in sheet.iter_rows():
            for cell in cells:
                if isinstance(cell.value, str):
                    cell.data_type = "s"


def export_facts_csv(
    path: Path,
    facts: list[FactRecord],
    sources_by_id: dict[str, SourceDocumentMeta],
    *,
    spreadsheet_safe: bool = True,
) -> Path:
    """Export mapped facts and their source provenance to CSV."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "fact_id",
        "revision_id",
        "account_id",
        "raw_label",
        "value",
        "value_state",
        "scale",
        "currency",
        "source_file",
        "source_sha256",
        "source_locator",
        "notes",
    ]
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for fact in facts:
            src = sources_by_id.get(fact.source_id or "")
            raw_label = _safe_text_cell(fact.raw_label) if spreadsheet_safe else fact.raw_label
            notes = _safe_text_cell(fact.notes) if spreadsheet_safe else fact.notes
            locator = (
                _safe_text_cell(fact.source_locator) if spreadsheet_safe else fact.source_locator
            )
            src_name = src.original_name if src else ""
            if spreadsheet_safe:
                src_name = _safe_text_cell(src_name)
            writer.writerow(
                [
                    fact.id,
                    fact.revision_id,
                    _safe_text_cell(fact.account_id or "")
                    if spreadsheet_safe
                    else fact.account_id or "",
                    raw_label,
                    fact.value_text if fact.value_text is not None else "",
                    fact.value_state.value,
                    fact.scale,
                    _safe_text_cell(fact.currency) if spreadsheet_safe else fact.currency,
                    src_name,
                    src.sha256 if src else "",
                    locator,
                    notes,
                ]
            )
    return p


def export_financials_companion(
    csv_path: Path,
    xlsx_path: Path,
    *,
    issuer_code: str,
    period_ends: list[str],
    statement_rows: Sequence[StatementRow],
    metrics: Sequence[MetricResult],
    sources_by_id: dict[str, SourceDocumentMeta],
) -> tuple[Path, Path]:
    """Export editable companion CSV and XLSX with statements, ratios, and source provenance."""
    import openpyxl

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    # CSV: Ratios & operands with source references
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "issuer_code",
                "period_end",
                "metric_id",
                "formula_version",
                "value",
                "unit",
                "status",
                "formula",
                "operands_and_sources",
                "warnings",
            ]
        )
        for m in metrics:
            op_parts: list[str] = []
            for o in getattr(m, "operands", ()):
                src = sources_by_id.get(o.source_id or "")
                sref = (
                    f"{src.original_name}#{o.source_locator}({src.sha256[:10]})"
                    if src
                    else o.source_locator
                )
                vstr = format(o.value, "f") if o.value is not None else o.value_state.value
                op_parts.append(f"{o.name}={vstr}[{sref}]")
            val = getattr(m, "value", None)
            w.writerow(
                [
                    _safe_text_cell(issuer_code),
                    getattr(m, "period_end", ""),
                    getattr(m, "metric_id", ""),
                    getattr(m, "formula_version", ""),
                    format(val, "f") if val is not None else "",
                    getattr(m, "unit", ""),
                    m.status.value,
                    _safe_text_cell(getattr(m, "formula_text", "")),
                    _safe_text_cell("; ".join(op_parts)),
                    _safe_text_cell("; ".join(getattr(m, "warnings", ()))),
                ]
            )

    # XLSX: Multi-sheet companion workbook (Statements, Ratios, Sources)
    wb = openpyxl.Workbook()
    ws_stmt = wb.active
    assert ws_stmt is not None
    ws_stmt.title = "Statements"
    ws_stmt.append(["Statement", "Account ID", "Label (EN)", "Label (AR)", *period_ends])
    for row in statement_rows:
        vals_map = getattr(row, "values_by_period", {})
        states_map = getattr(row, "states_by_period", {})
        row_cells: list[object] = [
            getattr(row, "statement_kind", ""),
            getattr(row, "account_id", ""),
            _safe_text_cell(getattr(row, "label_en", "")),
            _safe_text_cell(getattr(row, "label_ar", "")),
        ]
        for pe in period_ends:
            v = vals_map.get(pe)
            row_cells.append(format(v, "f") if v is not None else states_map.get(pe, "Missing"))
        ws_stmt.append([str(c) for c in row_cells])

    ws_rat = wb.create_sheet("Ratios")
    ws_rat.append(
        ["Period", "Metric ID", "Version", "Value", "Unit", "Status", "Formula", "Warnings"]
    )
    for m in metrics:
        val = getattr(m, "value", None)
        ws_rat.append(
            [
                getattr(m, "period_end", ""),
                getattr(m, "metric_id", ""),
                getattr(m, "formula_version", ""),
                format(val, "f") if val is not None else "",
                getattr(m, "unit", ""),
                m.status.value,
                _safe_text_cell(getattr(m, "formula_text", "")),
                _safe_text_cell("; ".join(getattr(m, "warnings", ()))),
            ]
        )

    ws_src = wb.create_sheet("Sources")
    ws_src.append(["Source ID", "Original Name", "SHA-256", "Period Label", "Note"])
    for src in sources_by_id.values():
        ws_src.append(
            [
                src.id,
                _safe_text_cell(src.original_name),
                src.sha256,
                _safe_text_cell(src.period_label or ""),
                _safe_text_cell(src.source_note),
            ]
        )

    # All workbook text is literal, even if a future field contains a formula prefix.
    make_workbook_text_literal(wb)
    wb.save(xlsx_path)
    return csv_path, xlsx_path


def export_forecast_csv(
    path: Path, result_years: list[dict[str, str | None]], *, spreadsheet_safe: bool = True
) -> Path:
    """Export forecast year lines with provenance-friendly headers."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not result_years:
        headers = ["year"]
    else:
        headers = list(result_years[0].keys())
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([_safe_text_cell(h) if spreadsheet_safe else h for h in headers])
        for row in result_years:
            writer.writerow(
                [
                    safe_csv_value(str(row.get(h) or "")) if spreadsheet_safe else row.get(h, "")
                    for h in headers
                ]
            )
    return p


def export_valuation_csv(
    path: Path, rows: list[tuple[str, str]], *, spreadsheet_safe: bool = True
) -> Path:
    """Export valuation bridge / DCF trace as two-column CSV."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["item", "value"])
        for item, value in rows:
            safe_item = _safe_text_cell(item) if spreadsheet_safe else item
            writer.writerow([safe_item, safe_csv_value(value) if spreadsheet_safe else value])
    return p
