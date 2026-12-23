"""Staged CSV and XLSX statement importers. Bounded, safe, Decimal-only."""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from vanguard.domain.amount import AmountError, ValueState, canonical_decimal_text
from vanguard.domain.facts import StagedFactRow
from vanguard.domain.text_normalize import normalize_search_text
from vanguard.infrastructure.xlsx_safety import UnsafeWorkbook, validate_xlsx_archive

MAX_IMPORT_BYTES = 20 * 1024 * 1024  # 20 MB approved default
MAX_IMPORT_ROWS = 50_000
MAX_IMPORT_COLUMNS = 128

REQUIRED_COLUMNS = (
    "issuer_id",
    "period_start",
    "period_end",
    "period_type",
    "scope",
    "basis",
    "account_alias",
    "value",
    "scale",
    "currency",
    "source_file",
    "source_locator",
    "state",
)


class ImportError_(ValueError):
    """Structured import validation error."""


@dataclass
class StagedImport:
    file_path: Path
    file_kind: str  # csv | xlsx
    columns: list[str]
    rows: list[StagedFactRow] = field(default_factory=list)
    file_errors: list[str] = field(default_factory=list)
    file_warnings: list[str] = field(default_factory=list)

    @property
    def has_critical_errors(self) -> bool:
        return bool(self.file_errors) or any(r.errors for r in self.rows)


def _parse_state(raw_state: str, raw_value: str) -> ValueState:
    s = raw_state.strip()
    v = raw_value.strip()
    if not s:
        if not v or v.lower() == "missing":
            return ValueState.MISSING
        return ValueState.ENTERED
    for member in ValueState:
        if member.value.lower() == s.lower():
            return member
    raise ImportError_(f"unknown value state: {raw_state!r}")


def _validate_row(
    row_num: int,
    raw: dict[str, str],
    alias_map: dict[str, str],
    *,
    cached_formula: bool = False,
) -> StagedFactRow:
    errors: list[str] = []
    warnings: list[str] = []

    issuer_code = raw.get("issuer_id", "").strip()
    period_start = raw.get("period_start", "").strip()
    period_end = raw.get("period_end", "").strip()
    period_type = raw.get("period_type", "").strip() or "annual"
    scope = raw.get("scope", "").strip() or "consolidated"
    basis = raw.get("basis", "").strip() or "as-reported"
    raw_label = raw.get("account_alias", "").strip()
    raw_value = raw.get("value", "").strip()
    raw_scale = raw.get("scale", "").strip() or "1"
    currency = raw.get("currency", "").strip()
    source_file = raw.get("source_file", "").strip()
    source_locator = raw.get("source_locator", "").strip()
    raw_state = raw.get("state", "").strip()

    if not issuer_code:
        errors.append("missing issuer_id")
    if not period_start or not period_end:
        errors.append("missing period_start or period_end")
    if not raw_label:
        errors.append("missing account_alias")
    if not currency:
        errors.append("missing currency")
    if not source_locator:
        errors.append("missing source_locator")

    try:
        scale = int(raw_scale)
        if scale <= 0:
            errors.append(f"invalid scale: {raw_scale!r}")
    except ValueError:
        scale = 1
        errors.append(f"non-integer scale: {raw_scale!r}")

    try:
        state = _parse_state(raw_state, raw_value)
    except ImportError_ as exc:
        state = ValueState.INVALID
        errors.append(str(exc))

    value_text: str | None = None
    if state is ValueState.MISSING:
        if raw_value and raw_value.lower() != "missing":
            errors.append(f"Missing state must not carry numeric value {raw_value!r}")
    elif state is ValueState.NOT_APPLICABLE:
        value_text = None
    else:
        if not raw_value:
            errors.append("non-Missing state has empty value (use state=Missing for missing data)")
        else:
            try:
                value_text = canonical_decimal_text(raw_value)
            except AmountError as exc:
                errors.append(f"invalid decimal value {raw_value!r}: {exc}")

    norm = normalize_search_text(raw_label)
    account_id = alias_map.get(norm)
    if account_id is None and raw_label:
        warnings.append(f"unmapped account alias {raw_label!r}")

    if cached_formula:
        warnings.append("cached formula result in XLSX; verify manually before Ready")

    return StagedFactRow(
        row_number=row_num,
        issuer_code=issuer_code,
        period_start=period_start,
        period_end=period_end,
        period_type=period_type,
        scope=scope,
        basis=basis,
        raw_label=raw_label,
        account_id=account_id,
        raw_value=raw_value,
        value_text=value_text,
        value_state=state,
        scale=scale,
        currency=currency,
        source_file=source_file,
        source_locator=source_locator,
        warnings=warnings,
        errors=errors,
        cached_formula=cached_formula,
    )


def _post_validate_batch(staged: StagedImport) -> None:
    """Detect duplicate (issuer, period_end, account) and mixed currencies/scales per period."""
    seen: dict[tuple[str, str, str], int] = {}
    currencies_by_period: dict[tuple[str, str], set[str]] = {}
    for r in staged.rows:
        key = (r.issuer_code, r.period_end, r.account_id or r.raw_label)
        if key in seen:
            r.errors.append(f"duplicate fact for {key} (first seen at row {seen[key]})")
        else:
            seen[key] = r.row_number
        if r.currency:
            currencies_by_period.setdefault((r.issuer_code, r.period_end), set()).add(r.currency)

    for (iss, pend), currs in currencies_by_period.items():
        if len(currs) > 1:
            staged.file_errors.append(f"mixed currencies for {iss} period {pend}: {sorted(currs)}")


def stage_csv(
    path: Path,
    alias_map: dict[str, str],
    *,
    column_map: dict[str, str] | None = None,
    max_bytes: int = MAX_IMPORT_BYTES,
) -> StagedImport:
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ImportError_(f"CSV file not found or is symlink: {p}")
    if p.stat().st_size > max_bytes:
        raise ImportError_(f"CSV exceeds size limit {max_bytes} bytes")

    staged = StagedImport(file_path=p, file_kind="csv", columns=[])
    try:
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                staged.file_errors.append("CSV has no header row")
                return staged
            staged.columns = [c.strip() for c in reader.fieldnames if c]
            col_map = column_map or {}
            mapped_cols = {col_map.get(c, c) for c in staged.columns}
            missing = [c for c in REQUIRED_COLUMNS if c not in mapped_cols]
            if missing:
                staged.file_errors.append(f"missing required columns: {missing}")
                return staged

            for idx, raw_row in enumerate(reader, start=2):
                if idx > MAX_IMPORT_ROWS + 1:
                    staged.file_errors.append(f"row limit exceeded ({MAX_IMPORT_ROWS})")
                    break
                if None in raw_row:
                    staged.file_errors.append(f"row {idx}: malformed column count")
                    continue
                normalized: dict[str, str] = {}
                for k, v in raw_row.items():
                    if k is None:
                        continue
                    target = col_map.get(k.strip(), k.strip())
                    normalized[target] = "" if v is None else str(v)
                staged.rows.append(_validate_row(idx, normalized, alias_map))
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        staged.file_errors.append(f"failed to parse CSV: {exc}")
        return staged

    _post_validate_batch(staged)
    return staged


def stage_xlsx(
    path: Path,
    alias_map: dict[str, str],
    *,
    column_map: dict[str, str] | None = None,
    max_bytes: int = MAX_IMPORT_BYTES,
) -> StagedImport:
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ImportError_(f"XLSX file not found or is symlink: {p}")
    if p.suffix.lower() != ".xlsx":
        raise ImportError_(f"only .xlsx supported (macros/.xlsm rejected), got {p.suffix!r}")
    if p.stat().st_size > max_bytes:
        raise ImportError_(f"XLSX exceeds size limit {max_bytes} bytes")
    # Read a bounded byte snapshot once. Both readers use identical bytes.
    try:
        with p.open("rb") as stream:
            raw = stream.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ImportError_("XLSX exceeds size limit during read")
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            validate_xlsx_archive(zf, max_expanded_bytes=max_bytes * 4)
    except (OSError, zipfile.BadZipFile, UnsafeWorkbook) as exc:
        raise ImportError_(str(exc)) from exc

    import openpyxl

    staged = StagedImport(file_path=p, file_kind="xlsx", columns=[])
    wb_formula = None
    wb_cached = None
    try:
        wb_formula = openpyxl.load_workbook(
            io.BytesIO(raw), read_only=True, data_only=False, keep_links=False
        )
        wb_cached = openpyxl.load_workbook(
            io.BytesIO(raw), read_only=True, data_only=True, keep_links=False
        )
        ws_f = wb_formula.active
        ws_c = wb_cached.active
        if ws_f is None or ws_c is None:
            staged.file_errors.append("XLSX workbook has no active sheet")
            return staged
        if any(
            (sheet.max_column or 0) > MAX_IMPORT_COLUMNS
            or (sheet.max_row or 0) > MAX_IMPORT_ROWS + 1
            for sheet in (ws_f, ws_c)
        ):
            staged.file_errors.append("XLSX sheet exceeds row or column limit")
            return staged
        # Do not trust a workbook's declared dimensions to hide later rows.
        ws_f.reset_dimensions()
        ws_c.reset_dimensions()
        rows_f = ws_f.iter_rows(values_only=True)
        rows_c = ws_c.iter_rows(values_only=True)
        first = next(rows_f, None)
        next(rows_c, None)
        if first is None:
            staged.file_errors.append("XLSX sheet is empty")
            return staged
        if len(first) > MAX_IMPORT_COLUMNS:
            staged.file_errors.append("XLSX header exceeds column limit")
            return staged
        header = [str(c).strip() if c is not None else "" for c in first]
        staged.columns = [c for c in header if c]
        col_map = column_map or {}
        mapped = [col_map.get(c, c) for c in staged.columns]
        if len(set(mapped)) != len(mapped):
            staged.file_errors.append("duplicate mapped XLSX column")
            return staged
        missing = [c for c in REQUIRED_COLUMNS if c not in mapped]
        if missing:
            staged.file_errors.append(f"missing required columns: {missing}")
            return staged
        for idx, (rf, rc) in enumerate(zip(rows_f, rows_c, strict=True), start=2):
            if idx > MAX_IMPORT_ROWS + 1:
                staged.file_errors.append(f"row limit exceeded ({MAX_IMPORT_ROWS})")
                break
            if len(rf) > MAX_IMPORT_COLUMNS or len(rc) > MAX_IMPORT_COLUMNS:
                staged.file_errors.append(f"column limit exceeded ({MAX_IMPORT_COLUMNS})")
                break
            if len(rf) > len(header) and any(v is not None for v in rf[len(header) :]):
                staged.file_errors.append(f"row {idx}: unexpected data outside header")
                continue
            if all(v is None or str(v).strip() == "" for v in rf):
                continue
            row_dict: dict[str, str] = {}
            has_formula = False
            for col_i, col_name in enumerate(header):
                if not col_name:
                    continue
                target = col_map.get(col_name, col_name)
                vf: Any = rf[col_i] if col_i < len(rf) else None
                vc: Any = rc[col_i] if col_i < len(rc) else None
                if isinstance(vf, str) and vf.startswith("="):
                    has_formula = True
                    val_str = "" if vc is None else str(vc)
                else:
                    val_str = "" if vf is None else str(vf)
                row_dict[target] = val_str
            staged.rows.append(_validate_row(idx, row_dict, alias_map, cached_formula=has_formula))
    except Exception as exc:  # noqa: BLE001 - malformed workbook parser boundary; fail closed
        staged.file_errors.append(f"failed to parse XLSX: {type(exc).__name__}")
    finally:
        if wb_formula is not None:
            wb_formula.close()
        if wb_cached is not None:
            wb_cached.close()

    _post_validate_batch(staged)
    return staged
