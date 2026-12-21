"""Safe CSV export of mapped facts with original source references."""

from __future__ import annotations

import csv
from pathlib import Path

from vanguard.domain.facts import FactRecord, SourceDocumentMeta

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_text_cell(value: str) -> str:
    """Guard against spreadsheet formula injection on text fields."""
    if value and value[0] in _FORMULA_PREFIXES:
        return "'" + value
    return value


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
                    fact.account_id or "",
                    raw_label,
                    fact.value_text if fact.value_text is not None else "",
                    fact.value_state.value,
                    fact.scale,
                    fact.currency,
                    src_name,
                    src.sha256 if src else "",
                    locator,
                    notes,
                ]
            )
    return p
