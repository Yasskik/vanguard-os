"""SQLite repository for evidence documents, taxonomy, periods, revisions, facts, and validation."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from vanguard.domain.amount import ValueState
from vanguard.domain.facts import (
    DEFAULT_TAXONOMY,
    AccountDefinition,
    FactRecord,
    PeriodRecord,
    RevisionStatus,
    SourceDocumentMeta,
    StatementRevision,
)
from vanguard.domain.reconciliation import ReconciliationCheck
from vanguard.domain.text_normalize import normalize_search_text
from vanguard.infrastructure.audit import record_event


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def seed_default_taxonomy(conn: sqlite3.Connection) -> None:
    """Idempotently seed the standard account taxonomy and English/Arabic aliases."""
    for acct in DEFAULT_TAXONOMY:
        conn.execute(
            """
            INSERT OR IGNORE INTO account_definition
                (id, label_en, label_ar, statement_kind, sign_rule, taxonomy_version)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                acct.id,
                acct.label_en,
                acct.label_ar,
                acct.statement_kind,
                acct.sign_rule,
                acct.taxonomy_version,
            ),
        )
        for alias in (acct.id, acct.label_en, acct.label_ar):
            norm = normalize_search_text(alias)
            if not norm:
                continue
            conn.execute(
                """
                INSERT OR IGNORE INTO account_alias
                    (id, alias, alias_norm, account_id, mapping_version)
                VALUES (?, ?, ?, ?, ?)
                """,
                (f"aa-{uuid.uuid4().hex[:12]}", alias, norm, acct.id, acct.taxonomy_version),
            )
    # Mapping v1.1: additional corporate fixture aliases (preserving raw labels)
    extra_aliases = (
        ("net_income_common", "net_income"),
        ("tax_expense", "taxes"),
        ("other_fx_cash_effects", "other_cash"),
        ("liabilities_plus_equity", "total_liabilities_and_equity"),
    )
    for alias, acct_id in extra_aliases:
        norm = normalize_search_text(alias)
        conn.execute(
            """
            INSERT OR IGNORE INTO account_alias
                (id, alias, alias_norm, account_id, mapping_version)
            VALUES (?, ?, ?, ?, '1.1')
            """,
            (f"aa-v11-{norm}", alias, norm, acct_id),
        )
        conn.execute(
            """
            UPDATE fact
            SET account_id = ?, mapping_version = '1.1', notes = ''
            WHERE account_id IS NULL AND lower(trim(raw_label)) = ?
            """,
            (acct_id, norm),
        )
    conn.commit()


def get_alias_map(conn: sqlite3.Connection) -> dict[str, str]:
    rows = conn.execute("SELECT alias_norm, account_id FROM account_alias").fetchall()
    return {str(r["alias_norm"]): str(r["account_id"]) for r in rows}


def list_accounts(conn: sqlite3.Connection) -> list[AccountDefinition]:
    rows = conn.execute("SELECT * FROM account_definition ORDER BY statement_kind, id").fetchall()
    return [
        AccountDefinition(
            id=str(r["id"]),
            label_en=str(r["label_en"]),
            label_ar=str(r["label_ar"]),
            statement_kind=str(r["statement_kind"]),
            sign_rule=str(r["sign_rule"]),
            taxonomy_version=str(r["taxonomy_version"]),
        )
        for r in rows
    ]


def register_source_document(
    conn: sqlite3.Connection,
    *,
    original_name: str,
    sha256: str,
    size_bytes: int,
    media_type: str,
    managed_path: str,
    issuer_id: str | None = None,
    publication_date: str | None = None,
    period_label: str | None = None,
    language: str = "en",
    source_note: str = "",
) -> SourceDocumentMeta:
    existing = find_source_by_sha(conn, sha256)
    if existing is not None:
        if issuer_id and not existing.issuer_id:
            conn.execute(
                "UPDATE source_document SET issuer_id = ? WHERE id = ?",
                (issuer_id, existing.id),
            )
            conn.commit()
            return get_source_document(conn, existing.id)
        return existing

    doc_id = f"doc-{uuid.uuid4().hex[:12]}"
    ts = _now()
    conn.execute(
        """
        INSERT INTO source_document (
            id, original_name, sha256, added_at, size_bytes, media_type,
            managed_path, issuer_id, publication_date, period_label, language, source_note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            doc_id,
            original_name,
            sha256,
            ts,
            size_bytes,
            media_type,
            managed_path,
            issuer_id,
            publication_date,
            period_label,
            language.strip() or "en",
            source_note.strip(),
        ),
    )
    record_event(
        conn,
        action="evidence.attach",
        entity_type="source_document",
        entity_id=doc_id,
        summary=f"Attached {original_name} ({size_bytes} B, sha256={sha256[:12]})",
    )
    conn.commit()
    return get_source_document(conn, doc_id)


def _row_to_source(r: sqlite3.Row) -> SourceDocumentMeta:
    return SourceDocumentMeta(
        id=str(r["id"]),
        sha256=str(r["sha256"]),
        original_name=str(r["original_name"]),
        added_at=str(r["added_at"]),
        size_bytes=int(r["size_bytes"] or 0),
        media_type=str(r["media_type"] or "application/octet-stream"),
        managed_path=str(r["managed_path"] or ""),
        issuer_id=str(r["issuer_id"]) if r["issuer_id"] is not None else None,
        publication_date=str(r["publication_date"]) if r["publication_date"] is not None else None,
        period_label=str(r["period_label"]) if r["period_label"] is not None else None,
        language=str(r["language"] or "en"),
        source_note=str(r["source_note"] or ""),
    )


def get_source_document(conn: sqlite3.Connection, doc_id: str) -> SourceDocumentMeta:
    r = conn.execute("SELECT * FROM source_document WHERE id = ?", (doc_id,)).fetchone()
    if r is None:
        raise ValueError(f"source document not found: {doc_id}")
    return _row_to_source(r)


def find_source_by_sha(conn: sqlite3.Connection, sha256: str) -> SourceDocumentMeta | None:
    r = conn.execute("SELECT * FROM source_document WHERE sha256 = ?", (sha256,)).fetchone()
    return _row_to_source(r) if r is not None else None


def find_source_by_name(
    conn: sqlite3.Connection, original_name: str, issuer_id: str | None = None
) -> SourceDocumentMeta | None:
    if issuer_id:
        r = conn.execute(
            "SELECT * FROM source_document WHERE original_name = ? AND issuer_id = ? LIMIT 1",
            (original_name, issuer_id),
        ).fetchone()
        if r is not None:
            return _row_to_source(r)
    r = conn.execute(
        "SELECT * FROM source_document WHERE original_name = ? LIMIT 1",
        (original_name,),
    ).fetchone()
    return _row_to_source(r) if r is not None else None


def list_source_documents(
    conn: sqlite3.Connection, *, issuer_id: str | None = None
) -> list[SourceDocumentMeta]:
    if issuer_id:
        rows = conn.execute(
            "SELECT * FROM source_document WHERE issuer_id = ? ORDER BY added_at DESC",
            (issuer_id,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM source_document ORDER BY added_at DESC").fetchall()
    return [_row_to_source(r) for r in rows]


def get_or_create_period(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    period_start: str,
    period_end: str,
    period_type: str = "annual",
    scope: str = "consolidated",
    basis: str = "as-reported",
) -> PeriodRecord:
    r = conn.execute(
        """
        SELECT * FROM period
        WHERE issuer_id = ? AND period_start = ? AND period_end = ?
          AND period_type = ? AND scope = ? AND basis = ?
        """,
        (issuer_id, period_start, period_end, period_type, scope, basis),
    ).fetchone()
    if r is None:
        pid = f"per-{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO period (id, issuer_id, period_start, period_end, period_type, scope, basis)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, issuer_id, period_start, period_end, period_type, scope, basis),
        )
        conn.commit()
        r = conn.execute("SELECT * FROM period WHERE id = ?", (pid,)).fetchone()
    assert r is not None
    return PeriodRecord(
        id=str(r["id"]),
        issuer_id=str(r["issuer_id"]),
        period_start=str(r["period_start"]),
        period_end=str(r["period_end"]),
        period_type=str(r["period_type"]),
        scope=str(r["scope"]),
        basis=str(r["basis"]),
    )


def get_period(conn: sqlite3.Connection, period_id: str) -> PeriodRecord:
    r = conn.execute("SELECT * FROM period WHERE id = ?", (period_id,)).fetchone()
    if r is None:
        raise ValueError(f"period not found: {period_id}")
    return PeriodRecord(
        id=str(r["id"]),
        issuer_id=str(r["issuer_id"]),
        period_start=str(r["period_start"]),
        period_end=str(r["period_end"]),
        period_type=str(r["period_type"]),
        scope=str(r["scope"]),
        basis=str(r["basis"]),
    )


def list_periods(conn: sqlite3.Connection, issuer_id: str) -> list[PeriodRecord]:
    rows = conn.execute(
        "SELECT * FROM period WHERE issuer_id = ? ORDER BY period_end DESC",
        (issuer_id,),
    ).fetchall()
    return [
        PeriodRecord(
            id=str(r["id"]),
            issuer_id=str(r["issuer_id"]),
            period_start=str(r["period_start"]),
            period_end=str(r["period_end"]),
            period_type=str(r["period_type"]),
            scope=str(r["scope"]),
            basis=str(r["basis"]),
        )
        for r in rows
    ]


def _row_to_revision(r: sqlite3.Row) -> StatementRevision:
    return StatementRevision(
        id=str(r["id"]),
        period_id=str(r["period_id"]),
        source_id=str(r["source_id"]) if r["source_id"] is not None else None,
        revision_no=int(r["revision_no"]),
        status=RevisionStatus(str(r["status"])),
        reason=str(r["reason"]),
        supersedes_id=str(r["supersedes_id"]) if r["supersedes_id"] is not None else None,
        created_at=str(r["created_at"]),
    )


def create_revision(
    conn: sqlite3.Connection,
    *,
    period_id: str,
    source_id: str | None = None,
    status: RevisionStatus = RevisionStatus.DRAFT,
    reason: str = "",
    supersedes_id: str | None = None,
) -> StatementRevision:
    row = conn.execute(
        "SELECT COALESCE(MAX(revision_no), 0) FROM statement_revision WHERE period_id = ?",
        (period_id,),
    ).fetchone()
    next_no = int(row[0]) + 1
    rid = f"rev-{uuid.uuid4().hex[:12]}"
    ts = _now()
    if supersedes_id:
        conn.execute(
            "UPDATE statement_revision SET status = ? WHERE id = ?",
            (RevisionStatus.SUPERSEDED.value, supersedes_id),
        )
    conn.execute(
        """
        INSERT INTO statement_revision
            (id, period_id, source_id, revision_no, status, reason, supersedes_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (rid, period_id, source_id, next_no, status.value, reason.strip(), supersedes_id, ts),
    )
    record_event(
        conn,
        action="revision.create",
        entity_type="statement_revision",
        entity_id=rid,
        summary=f"Created rev {next_no} ({status.value}): {reason.strip()}",
    )
    conn.commit()
    return get_revision(conn, rid)


def get_revision(conn: sqlite3.Connection, revision_id: str) -> StatementRevision:
    r = conn.execute("SELECT * FROM statement_revision WHERE id = ?", (revision_id,)).fetchone()
    if r is None:
        raise ValueError(f"revision not found: {revision_id}")
    return _row_to_revision(r)


def list_revisions(
    conn: sqlite3.Connection, issuer_id: str, *, period_id: str | None = None
) -> list[StatementRevision]:
    if period_id:
        rows = conn.execute(
            "SELECT * FROM statement_revision WHERE period_id = ? ORDER BY revision_no DESC",
            (period_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT sr.* FROM statement_revision sr
            JOIN period p ON p.id = sr.period_id
            WHERE p.issuer_id = ?
            ORDER BY p.period_end DESC, sr.revision_no DESC
            """,
            (issuer_id,),
        ).fetchall()
    return [_row_to_revision(r) for r in rows]


def update_revision_status(
    conn: sqlite3.Connection, revision_id: str, status: RevisionStatus
) -> StatementRevision:
    conn.execute(
        "UPDATE statement_revision SET status = ? WHERE id = ?",
        (status.value, revision_id),
    )
    record_event(
        conn,
        action="revision.status",
        entity_type="statement_revision",
        entity_id=revision_id,
        summary=f"Revision status -> {status.value}",
    )
    conn.commit()
    return get_revision(conn, revision_id)


def insert_fact(
    conn: sqlite3.Connection,
    *,
    revision_id: str,
    account_id: str | None,
    raw_label: str,
    value_text: str | None,
    value_state: ValueState,
    scale: int,
    currency: str,
    source_id: str | None,
    source_locator: str,
    denomination: str = "",
    mapping_version: str = "1.0",
    notes: str = "",
) -> FactRecord:
    fid = f"fct-{uuid.uuid4().hex[:12]}"
    stored_val = None if value_state is ValueState.MISSING else value_text
    conn.execute(
        """
        INSERT INTO fact (
            id, revision_id, account_id, raw_label, value_text, value_state,
            scale, currency, denomination, source_id, source_locator, mapping_version, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            fid,
            revision_id,
            account_id,
            raw_label,
            stored_val,
            value_state.value,
            scale,
            currency,
            denomination,
            source_id,
            source_locator,
            mapping_version,
            notes,
        ),
    )
    return FactRecord(
        id=fid,
        revision_id=revision_id,
        account_id=account_id,
        raw_label=raw_label,
        value_text=stored_val,
        value_state=value_state,
        scale=scale,
        currency=currency,
        denomination=denomination,
        source_id=source_id,
        source_locator=source_locator,
        mapping_version=mapping_version,
        notes=notes,
    )


def _row_to_fact(r: sqlite3.Row) -> FactRecord:
    return FactRecord(
        id=str(r["id"]),
        revision_id=str(r["revision_id"]),
        account_id=str(r["account_id"]) if r["account_id"] is not None else None,
        raw_label=str(r["raw_label"]),
        value_text=str(r["value_text"]) if r["value_text"] is not None else None,
        value_state=ValueState(str(r["value_state"])),
        scale=int(r["scale"]),
        currency=str(r["currency"]),
        denomination=str(r["denomination"]),
        source_id=str(r["source_id"]) if r["source_id"] is not None else None,
        source_locator=str(r["source_locator"]),
        mapping_version=str(r["mapping_version"]),
        notes=str(r["notes"]),
    )


def list_facts(conn: sqlite3.Connection, revision_id: str) -> list[FactRecord]:
    rows = conn.execute(
        "SELECT * FROM fact WHERE revision_id = ? ORDER BY rowid ASC",
        (revision_id,),
    ).fetchall()
    return [_row_to_fact(r) for r in rows]


def get_fact(conn: sqlite3.Connection, fact_id: str) -> FactRecord:
    r = conn.execute("SELECT * FROM fact WHERE id = ?", (fact_id,)).fetchone()
    if r is None:
        raise ValueError(f"fact not found: {fact_id}")
    return _row_to_fact(r)


def save_validation_results(
    conn: sqlite3.Connection, revision_id: str, checks: list[ReconciliationCheck]
) -> None:
    conn.execute("DELETE FROM validation_result WHERE revision_id = ?", (revision_id,))
    ts = _now()
    for c in checks:
        conn.execute(
            """
            INSERT INTO validation_result (
                id, revision_id, check_id, status, difference_text,
                tolerance_text, severity, message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"val-{uuid.uuid4().hex[:12]}",
                revision_id,
                c.check_id,
                c.status.value,
                format(c.difference, "f") if c.difference is not None else None,
                format(c.tolerance, "f"),
                c.severity,
                c.message,
                ts,
            ),
        )
    conn.commit()


def list_validation_results(
    conn: sqlite3.Connection, revision_id: str
) -> list[ReconciliationCheck]:
    rows = conn.execute(
        "SELECT * FROM validation_result WHERE revision_id = ? ORDER BY check_id ASC",
        (revision_id,),
    ).fetchall()
    return [
        ReconciliationCheck(
            check_id=str(r["check_id"]),
            status=RevisionStatus(str(r["status"])),
            difference=Decimal(str(r["difference_text"]))
            if r["difference_text"] is not None
            else None,
            tolerance=Decimal(str(r["tolerance_text"]))
            if r["tolerance_text"] is not None
            else Decimal(0),
            severity=str(r["severity"]),
            message=str(r["message"]),
        )
        for r in rows
    ]


def add_stale_marker(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    revision_id: str,
    reason: str,
) -> str:
    mid = f"stl-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO stale_marker (id, issuer_id, source_revision_id, reason, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (mid, issuer_id, revision_id, reason.strip(), _now()),
    )
    record_event(
        conn,
        action="downstream.mark_stale",
        entity_type="statement_revision",
        entity_id=revision_id,
        summary=f"Marked downstream stale: {reason.strip()}",
    )
    conn.commit()
    return mid


def list_stale_markers(
    conn: sqlite3.Connection, *, issuer_id: str | None = None
) -> list[dict[str, str]]:
    if issuer_id:
        rows = conn.execute(
            "SELECT * FROM stale_marker WHERE issuer_id = ? AND resolved_at IS NULL ORDER BY created_at DESC",
            (issuer_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM stale_marker WHERE resolved_at IS NULL ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def record_import_batch(
    conn: sqlite3.Connection,
    *,
    document_id: str | None,
    issuer_id: str | None,
    row_count: int,
    status: str,
) -> str:
    bid = f"imp-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO import_batch (id, document_id, issuer_id, status, row_count, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (bid, document_id, issuer_id, status, row_count, _now()),
    )
    record_event(
        conn,
        action="import.batch",
        entity_type="import_batch",
        entity_id=bid,
        summary=f"Import batch ({row_count} rows): {status}",
    )
    conn.commit()
    return bid
