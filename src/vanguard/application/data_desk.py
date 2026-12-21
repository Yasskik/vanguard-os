"""Application service for Data Desk: staged imports, revisions, reconciliation, and inspection."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from vanguard.domain.amount import ValueState, canonical_decimal_text
from vanguard.domain.facts import (
    FactRecord,
    PeriodRecord,
    RevisionStatus,
    SourceDocumentMeta,
    StagedFactRow,
    StatementRevision,
)
from vanguard.domain.reconciliation import ReconciliationCheck, reconcile_facts
from vanguard.infrastructure.export import export_facts_csv
from vanguard.infrastructure.importers import (
    ImportError_,
    StagedImport,
    stage_csv,
    stage_xlsx,
)
from vanguard.infrastructure.repositories import companies_repo, data_desk_repo
from vanguard.infrastructure.vault import VaultError, resolve_managed_path, sha256_path


@dataclass(frozen=True)
class CommitResult:
    revisions: list[StatementRevision]
    checks_by_revision: dict[str, list[ReconciliationCheck]]
    batch_id: str


@dataclass(frozen=True)
class FactSourceInspection:
    fact: FactRecord
    revision: StatementRevision
    period: PeriodRecord
    source: SourceDocumentMeta | None
    managed_abspath: Path | None
    hash_verified: bool


def stage_import_file(
    conn: sqlite3.Connection,
    path: Path,
    *,
    column_map: dict[str, str] | None = None,
) -> StagedImport:
    alias_map = data_desk_repo.get_alias_map(conn)
    ext = Path(path).suffix.lower()
    if ext == ".csv":
        return stage_csv(path, alias_map, column_map=column_map)
    if ext == ".xlsx":
        return stage_xlsx(path, alias_map, column_map=column_map)
    raise ImportError_(f"unsupported import extension {ext!r}; use .csv or .xlsx")


def commit_staged_import(
    conn: sqlite3.Connection,
    staged: StagedImport,
    *,
    tolerance: Decimal = Decimal(0),
    allow_draft_on_error: bool = True,
    reason: str = "Staged import commit",
) -> CommitResult:
    """Atomically commit a staged import into statement revision(s) and run reconciliation.

    Critical errors may save a Draft/Blocked revision if allow_draft_on_error=True,
    but NEVER mark a revision Ready. If file_errors exist, raises ImportError_ and leaves DB clean.
    """
    if staged.file_errors:
        raise ImportError_(f"cannot commit staged import with file errors: {staged.file_errors}")
    if not staged.rows:
        raise ImportError_("staged import has no rows to commit")
    if staged.has_critical_errors and not allow_draft_on_error:
        raise ImportError_("staged import has critical row errors")

    grouped: dict[tuple[str, str, str, str, str, str], list[StagedFactRow]] = {}
    for row in staged.rows:
        key = (
            row.issuer_code.upper(),
            row.period_start,
            row.period_end,
            row.period_type,
            row.scope,
            row.basis,
        )
        grouped.setdefault(key, []).append(row)

    issuers_by_code = {}
    for code, *_rest in grouped:
        iss = companies_repo.get_issuer_by_code(conn, code)
        if iss is None:
            raise ImportError_(f"unknown issuer_id in import: {code!r}")
        issuers_by_code[code] = iss

    created_revisions: list[StatementRevision] = []
    checks_by_rev: dict[str, list[ReconciliationCheck]] = {}
    first_issuer_id: str | None = None
    first_doc_id: str | None = None

    for (code, p_start, p_end, p_type, scope, basis), rows in grouped.items():
        iss = issuers_by_code[code]
        first_issuer_id = first_issuer_id or iss.id
        period = data_desk_repo.get_or_create_period(
            conn,
            issuer_id=iss.id,
            period_start=p_start,
            period_end=p_end,
            period_type=p_type,
            scope=scope,
            basis=basis,
        )
        existing_revs = data_desk_repo.list_revisions(conn, iss.id, period_id=period.id)
        prev_id = existing_revs[0].id if existing_revs else None
        rev = data_desk_repo.create_revision(
            conn,
            period_id=period.id,
            status=RevisionStatus.DRAFT,
            reason=reason,
            supersedes_id=prev_id,
        )
        if prev_id is not None:
            data_desk_repo.add_stale_marker(
                conn,
                issuer_id=iss.id,
                revision_id=rev.id,
                reason=f"Superseded revision {prev_id}: {reason}",
            )

        inserted: list[FactRecord] = []
        row_has_error = False
        row_has_cached_formula = False
        for r in rows:
            if r.errors:
                row_has_error = True
            if r.cached_formula:
                row_has_cached_formula = True
            src = (
                data_desk_repo.find_source_by_name(conn, r.source_file, issuer_id=iss.id)
                if r.source_file
                else None
            )
            if src is not None and first_doc_id is None:
                first_doc_id = src.id
            note_parts = list(r.warnings) + [f"ERROR: {e}" for e in r.errors]
            store_state = r.value_state
            store_val = r.value_text
            if store_val is None and store_state not in {
                ValueState.MISSING,
                ValueState.NOT_APPLICABLE,
            }:
                store_state = ValueState.INVALID
                store_val = r.raw_value or "(uncached formula)"
            fct = data_desk_repo.insert_fact(
                conn,
                revision_id=rev.id,
                account_id=r.account_id,
                raw_label=r.raw_label,
                value_text=store_val,
                value_state=store_state,
                scale=r.scale,
                currency=r.currency or iss.reporting_currency,
                source_id=src.id if src else None,
                source_locator=r.source_locator,
                notes="; ".join(note_parts),
            )
            inserted.append(fct)
        conn.commit()

        recon_status, checks = reconcile_facts(inserted, tolerance=tolerance)
        data_desk_repo.save_validation_results(conn, rev.id, checks)

        if row_has_error or row_has_cached_formula:
            final_status = RevisionStatus.DRAFT
        else:
            final_status = recon_status

        rev = data_desk_repo.update_revision_status(conn, rev.id, final_status)
        created_revisions.append(rev)
        checks_by_rev[rev.id] = checks

    batch_id = data_desk_repo.record_import_batch(
        conn,
        document_id=first_doc_id,
        issuer_id=first_issuer_id,
        row_count=len(staged.rows),
        status="committed",
    )
    return CommitResult(
        revisions=created_revisions,
        checks_by_revision=checks_by_rev,
        batch_id=batch_id,
    )


def create_correction_revision(
    conn: sqlite3.Connection,
    *,
    original_revision_id: str,
    reason: str,
    corrections: dict[str, tuple[str | None, ValueState]],
    tolerance: Decimal = Decimal(0),
) -> tuple[StatementRevision, list[ReconciliationCheck]]:
    """Create a new statement revision with material corrections, preserving old facts.

    corrections maps account_id (or fact_id) -> (new_value_text, new_value_state).
    Writes a downstream stale_marker for the issuer.
    """
    clean_reason = reason.strip()
    if not clean_reason:
        raise ValueError("correction reason is required for a new revision")

    orig = data_desk_repo.get_revision(conn, original_revision_id)
    period = data_desk_repo.get_period(conn, orig.period_id)
    orig_facts = data_desk_repo.list_facts(conn, orig.id)
    new_rev = data_desk_repo.create_revision(
        conn,
        period_id=orig.period_id,
        source_id=orig.source_id,
        status=RevisionStatus.DRAFT,
        reason=clean_reason,
        supersedes_id=orig.id,
    )

    new_facts: list[FactRecord] = []
    for f in orig_facts:
        key = f.id if f.id in corrections else (f.account_id or "")
        if key in corrections:
            raw_val, new_state = corrections[key]
            val_text = (
                None
                if new_state in {ValueState.MISSING, ValueState.NOT_APPLICABLE}
                else (canonical_decimal_text(raw_val) if raw_val is not None else None)
            )
            nf = data_desk_repo.insert_fact(
                conn,
                revision_id=new_rev.id,
                account_id=f.account_id,
                raw_label=f.raw_label,
                value_text=val_text,
                value_state=new_state,
                scale=f.scale,
                currency=f.currency,
                source_id=f.source_id,
                source_locator=f.source_locator,
                denomination=f.denomination,
                notes=f"Corrected: {clean_reason}",
            )
        else:
            nf = data_desk_repo.insert_fact(
                conn,
                revision_id=new_rev.id,
                account_id=f.account_id,
                raw_label=f.raw_label,
                value_text=f.value_text,
                value_state=f.value_state,
                scale=f.scale,
                currency=f.currency,
                source_id=f.source_id,
                source_locator=f.source_locator,
                denomination=f.denomination,
                notes=f.notes,
            )
        new_facts.append(nf)
    conn.commit()

    recon_status, checks = reconcile_facts(new_facts, tolerance=tolerance)
    data_desk_repo.save_validation_results(conn, new_rev.id, checks)
    new_rev = data_desk_repo.update_revision_status(conn, new_rev.id, recon_status)

    data_desk_repo.add_stale_marker(
        conn,
        issuer_id=period.issuer_id,
        revision_id=new_rev.id,
        reason=f"Material correction from rev {orig.revision_no} -> {new_rev.revision_no}: {clean_reason}",
    )
    return new_rev, checks


def inspect_fact_source(
    conn: sqlite3.Connection, workspace_dir: Path, fact_id: str
) -> FactSourceInspection:
    fact = data_desk_repo.get_fact(conn, fact_id)
    rev = data_desk_repo.get_revision(conn, fact.revision_id)
    period = data_desk_repo.get_period(conn, rev.period_id)
    src: SourceDocumentMeta | None = None
    abspath: Path | None = None
    verified = False
    if fact.source_id:
        src = data_desk_repo.get_source_document(conn, fact.source_id)
        if src.managed_path:
            try:
                abspath = resolve_managed_path(workspace_dir, src.managed_path)
                verified = abspath.is_file() and sha256_path(abspath) == src.sha256
            except (VaultError, OSError):
                verified = False
    return FactSourceInspection(
        fact=fact,
        revision=rev,
        period=period,
        source=src,
        managed_abspath=abspath,
        hash_verified=verified,
    )


def export_revision_csv(
    conn: sqlite3.Connection,
    revision_id: str,
    dest_path: Path,
    *,
    spreadsheet_safe: bool = True,
) -> Path:
    facts = data_desk_repo.list_facts(conn, revision_id)
    sources = {d.id: d for d in data_desk_repo.list_source_documents(conn)}
    return export_facts_csv(dest_path, facts, sources, spreadsheet_safe=spreadsheet_safe)
