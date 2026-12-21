"""SQLite repository for issuers, aliases, securities, tickers, and watchlist."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, date, datetime, timedelta

from vanguard.domain.entities import (
    EntityError,
    Issuer,
    IssuerAlias,
    Security,
    SecurityIdentifier,
    intervals_overlap,
)
from vanguard.domain.text_normalize import normalize_search_text
from vanguard.infrastructure.audit import record_event


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _row_to_issuer(r: sqlite3.Row) -> Issuer:
    return Issuer(
        id=str(r["id"]),
        code=str(r["code"]) if r["code"] is not None else None,
        legal_name_en=str(r["legal_name_en"]),
        legal_name_ar=str(r["legal_name_ar"]),
        sector=str(r["sector"]),
        model_type=str(r["model_type"]),
        domicile=str(r["domicile"]),
        listing_status=str(r["listing_status"]),
        fiscal_year_end=str(r["fiscal_year_end"]),
        reporting_framework=str(r["reporting_framework"]),
        reporting_currency=str(r["reporting_currency"]),
        accounting_basis=str(r["accounting_basis"]),
        notes=str(r["notes"]),
        created_at=str(r["created_at"]),
        archived_at=str(r["archived_at"]) if r["archived_at"] is not None else None,
    )


def create_issuer(
    conn: sqlite3.Connection,
    *,
    code: str,
    legal_name_en: str,
    legal_name_ar: str = "",
    sector: str = "General",
    model_type: str = "corporate",
    domicile: str = "",
    listing_status: str = "listed",
    fiscal_year_end: str = "12-31",
    reporting_framework: str = "IFRS",
    reporting_currency: str = "USD",
    accounting_basis: str = "as-reported",
    notes: str = "",
    issuer_id: str | None = None,
) -> Issuer:
    clean_code = code.strip().upper()
    clean_en = legal_name_en.strip()
    if not clean_code or not clean_en:
        raise EntityError("issuer code and English legal name are required")
    iid = issuer_id or f"iss-{uuid.uuid4().hex[:12]}"
    ts = _now()
    try:
        conn.execute(
            """
            INSERT INTO issuer (
                id, code, legal_name_en, legal_name_ar, sector, model_type,
                domicile, listing_status, fiscal_year_end, reporting_framework,
                reporting_currency, accounting_basis, notes, created_at, archived_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            """,
            (
                iid,
                clean_code,
                clean_en,
                legal_name_ar.strip(),
                sector.strip() or "General",
                model_type.strip() or "corporate",
                domicile.strip(),
                listing_status.strip() or "listed",
                fiscal_year_end.strip() or "12-31",
                reporting_framework.strip() or "IFRS",
                reporting_currency.strip() or "USD",
                accounting_basis.strip() or "as-reported",
                notes.strip(),
                ts,
            ),
        )
    except sqlite3.IntegrityError as exc:
        raise EntityError(f"issuer code {clean_code!r} already exists") from exc
    record_event(
        conn,
        action="issuer.create",
        entity_type="issuer",
        entity_id=iid,
        summary=f"Created issuer {clean_code} ({clean_en})",
    )
    conn.commit()
    return get_issuer(conn, iid)


def get_issuer(conn: sqlite3.Connection, issuer_id: str) -> Issuer:
    row = conn.execute("SELECT * FROM issuer WHERE id = ?", (issuer_id,)).fetchone()
    if row is None:
        raise EntityError(f"issuer not found: {issuer_id}")
    return _row_to_issuer(row)


def get_issuer_by_code(conn: sqlite3.Connection, code: str) -> Issuer | None:
    row = conn.execute("SELECT * FROM issuer WHERE code = ?", (code.strip().upper(),)).fetchone()
    return _row_to_issuer(row) if row is not None else None


def update_issuer(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    legal_name_en: str | None = None,
    legal_name_ar: str | None = None,
    sector: str | None = None,
    model_type: str | None = None,
    fiscal_year_end: str | None = None,
    reporting_currency: str | None = None,
    accounting_basis: str | None = None,
    notes: str | None = None,
) -> Issuer:
    cur = get_issuer(conn, issuer_id)
    conn.execute(
        """
        UPDATE issuer SET
            legal_name_en = ?, legal_name_ar = ?, sector = ?, model_type = ?,
            fiscal_year_end = ?, reporting_currency = ?, accounting_basis = ?, notes = ?
        WHERE id = ?
        """,
        (
            cur.legal_name_en if legal_name_en is None else legal_name_en.strip(),
            cur.legal_name_ar if legal_name_ar is None else legal_name_ar.strip(),
            cur.sector if sector is None else sector.strip(),
            cur.model_type if model_type is None else model_type.strip(),
            cur.fiscal_year_end if fiscal_year_end is None else fiscal_year_end.strip(),
            cur.reporting_currency if reporting_currency is None else reporting_currency.strip(),
            cur.accounting_basis if accounting_basis is None else accounting_basis.strip(),
            cur.notes if notes is None else notes.strip(),
            issuer_id,
        ),
    )
    record_event(
        conn,
        action="issuer.update",
        entity_type="issuer",
        entity_id=issuer_id,
        summary=f"Updated issuer {cur.code or issuer_id}",
    )
    conn.commit()
    return get_issuer(conn, issuer_id)


def archive_issuer(conn: sqlite3.Connection, issuer_id: str, *, archived: bool = True) -> Issuer:
    """Archive or unarchive an issuer while preserving all historical references."""
    cur = get_issuer(conn, issuer_id)
    ts = _now() if archived else None
    conn.execute("UPDATE issuer SET archived_at = ? WHERE id = ?", (ts, issuer_id))
    record_event(
        conn,
        action="issuer.archive" if archived else "issuer.unarchive",
        entity_type="issuer",
        entity_id=issuer_id,
        summary=f"{'Archived' if archived else 'Unarchived'} issuer {cur.code or issuer_id}",
    )
    conn.commit()
    return get_issuer(conn, issuer_id)


def list_issuers(
    conn: sqlite3.Connection,
    *,
    include_archived: bool = False,
    sector: str | None = None,
    watchlist_only: bool = False,
) -> list[Issuer]:
    clauses: list[str] = []
    params: list[object] = []
    if not include_archived:
        clauses.append("i.archived_at IS NULL")
    if sector:
        clauses.append("i.sector = ?")
        params.append(sector)
    if watchlist_only:
        clauses.append(
            "EXISTS (SELECT 1 FROM security s JOIN watchlist_item w ON w.security_id = s.id "
            "WHERE s.issuer_id = i.id)"
        )
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT i.* FROM issuer i {where} ORDER BY i.code ASC"
    return [_row_to_issuer(r) for r in conn.execute(sql, params).fetchall()]


def add_alias(
    conn: sqlite3.Connection,
    issuer_id: str,
    alias: str,
    *,
    language: str = "en",
) -> IssuerAlias:
    get_issuer(conn, issuer_id)
    clean = alias.strip()
    if not clean:
        raise EntityError("alias cannot be empty")
    norm = normalize_search_text(clean)
    aid = f"als-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT OR IGNORE INTO issuer_alias (id, issuer_id, alias, alias_norm, language)
        VALUES (?, ?, ?, ?, ?)
        """,
        (aid, issuer_id, clean, norm, language.strip() or "en"),
    )
    record_event(
        conn,
        action="issuer.alias.add",
        entity_type="issuer",
        entity_id=issuer_id,
        summary=f"Added alias ({language}): {clean}",
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM issuer_alias WHERE issuer_id = ? AND alias_norm = ?",
        (issuer_id, norm),
    ).fetchone()
    assert row is not None
    return IssuerAlias(
        id=str(row["id"]),
        issuer_id=str(row["issuer_id"]),
        alias=str(row["alias"]),
        alias_norm=str(row["alias_norm"]),
        language=str(row["language"]),
    )


def list_aliases(conn: sqlite3.Connection, issuer_id: str) -> list[IssuerAlias]:
    rows = conn.execute(
        "SELECT * FROM issuer_alias WHERE issuer_id = ? ORDER BY language, alias",
        (issuer_id,),
    ).fetchall()
    return [
        IssuerAlias(
            id=str(r["id"]),
            issuer_id=str(r["issuer_id"]),
            alias=str(r["alias"]),
            alias_norm=str(r["alias_norm"]),
            language=str(r["language"]),
        )
        for r in rows
    ]


def search_issuers(
    conn: sqlite3.Connection,
    query: str,
    *,
    include_archived: bool = False,
) -> list[Issuer]:
    """Search issuers by code, English name, Arabic name, aliases, or ticker history."""
    q_norm = normalize_search_text(query)
    if not q_norm:
        return list_issuers(conn, include_archived=include_archived)

    candidates = list_issuers(conn, include_archived=include_archived)
    matched: list[Issuer] = []
    for iss in candidates:
        haystacks = [
            normalize_search_text(iss.code or ""),
            normalize_search_text(iss.legal_name_en),
            normalize_search_text(iss.legal_name_ar),
            normalize_search_text(iss.sector),
        ]
        for a in list_aliases(conn, iss.id):
            haystacks.append(a.alias_norm)
        for sec in list_securities(conn, iss.id):
            for ident in list_identifiers(conn, sec.id):
                haystacks.append(normalize_search_text(ident.ticker))
                haystacks.append(normalize_search_text(ident.exchange))
        if any(q_norm in h for h in haystacks if h):
            matched.append(iss)
    return matched


def _row_to_security(r: sqlite3.Row) -> Security:
    return Security(
        id=str(r["id"]),
        issuer_id=str(r["issuer_id"]),
        share_class=str(r["share_class"]),
        isin=str(r["isin"]) if r["isin"] is not None else None,
        nominal_value=str(r["nominal_value"]) if r["nominal_value"] is not None else None,
        listing_date=str(r["listing_date"]) if r["listing_date"] is not None else None,
        archived_at=str(r["archived_at"]) if r["archived_at"] is not None else None,
        created_at=str(r["created_at"]),
    )


def create_security(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    share_class: str = "Common",
    isin: str | None = None,
    nominal_value: str | None = None,
    listing_date: str | None = None,
    security_id: str | None = None,
) -> Security:
    get_issuer(conn, issuer_id)
    sid = security_id or f"sec-{uuid.uuid4().hex[:12]}"
    ts = _now()
    conn.execute(
        """
        INSERT INTO security (
            id, issuer_id, share_class, isin, nominal_value, listing_date, archived_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?)
        """,
        (sid, issuer_id, share_class.strip() or "Common", isin, nominal_value, listing_date, ts),
    )
    record_event(
        conn,
        action="security.create",
        entity_type="security",
        entity_id=sid,
        summary=f"Created {share_class} security for issuer {issuer_id}",
    )
    conn.commit()
    return get_security(conn, sid)


def get_security(conn: sqlite3.Connection, security_id: str) -> Security:
    r = conn.execute("SELECT * FROM security WHERE id = ?", (security_id,)).fetchone()
    if r is None:
        raise EntityError(f"security not found: {security_id}")
    return _row_to_security(r)


def list_securities(conn: sqlite3.Connection, issuer_id: str) -> list[Security]:
    rows = conn.execute(
        "SELECT * FROM security WHERE issuer_id = ? ORDER BY created_at ASC",
        (issuer_id,),
    ).fetchall()
    return [_row_to_security(r) for r in rows]


def _prev_day_iso(iso_date: str) -> str:
    d = date.fromisoformat(iso_date)
    return (d - timedelta(days=1)).isoformat()


def add_identifier(
    conn: sqlite3.Connection,
    *,
    security_id: str,
    exchange: str,
    ticker: str,
    effective_from: str,
    effective_to: str | None = None,
    close_previous: bool = False,
) -> SecurityIdentifier:
    """Assign an exchange/ticker interval to a security, rejecting overlapping duplicates."""
    get_security(conn, security_id)
    ex = exchange.strip().upper()
    tk = ticker.strip().upper()
    ef = effective_from.strip()
    et = effective_to.strip() if effective_to else None
    if not ex or not tk or not ef:
        raise EntityError("exchange, ticker, and effective_from are required")
    if et is not None and et < ef:
        raise EntityError(f"effective_to {et} precedes effective_from {ef}")

    existing = conn.execute(
        """
        SELECT id, security_id, effective_from, effective_to
        FROM security_identifier
        WHERE exchange = ? AND ticker = ?
        """,
        (ex, tk),
    ).fetchall()
    for row in existing:
        if intervals_overlap(ef, et, str(row["effective_from"]), row["effective_to"]):
            raise EntityError(
                f"overlapping ticker interval for {ex}:{tk} "
                f"({ef}..{et or 'open'} overlaps {row['effective_from']}..{row['effective_to'] or 'open'})"
            )

    if close_previous:
        open_rows = conn.execute(
            """
            SELECT id, effective_from FROM security_identifier
            WHERE security_id = ? AND exchange = ? AND effective_to IS NULL
            """,
            (security_id, ex),
        ).fetchall()
        for o in open_rows:
            if ef <= str(o["effective_from"]):
                raise EntityError(
                    f"new ticker effective_from {ef} must be after previous {o['effective_from']}"
                )
            prev_end = _prev_day_iso(ef)
            conn.execute(
                "UPDATE security_identifier SET effective_to = ? WHERE id = ?",
                (prev_end, str(o["id"])),
            )

    ident_id = f"tid-{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO security_identifier (
            id, security_id, exchange, ticker, effective_from, effective_to
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ident_id, security_id, ex, tk, ef, et),
    )
    record_event(
        conn,
        action="security.ticker.assign",
        entity_type="security",
        entity_id=security_id,
        summary=f"Assigned {ex}:{tk} from {ef} to {et or 'open'}",
    )
    conn.commit()
    return SecurityIdentifier(
        id=ident_id,
        security_id=security_id,
        exchange=ex,
        ticker=tk,
        effective_from=ef,
        effective_to=et,
    )


def list_identifiers(conn: sqlite3.Connection, security_id: str) -> list[SecurityIdentifier]:
    rows = conn.execute(
        """
        SELECT * FROM security_identifier
        WHERE security_id = ?
        ORDER BY effective_from ASC
        """,
        (security_id,),
    ).fetchall()
    return [
        SecurityIdentifier(
            id=str(r["id"]),
            security_id=str(r["security_id"]),
            exchange=str(r["exchange"]),
            ticker=str(r["ticker"]),
            effective_from=str(r["effective_from"]),
            effective_to=str(r["effective_to"]) if r["effective_to"] is not None else None,
        )
        for r in rows
    ]


def active_ticker_for_issuer(conn: sqlite3.Connection, issuer_id: str) -> str:
    row = conn.execute(
        """
        SELECT si.exchange, si.ticker
        FROM security s
        JOIN security_identifier si ON si.security_id = s.id
        WHERE s.issuer_id = ?
        ORDER BY (si.effective_to IS NULL) DESC, si.effective_from DESC
        LIMIT 1
        """,
        (issuer_id,),
    ).fetchone()
    if row is None:
        return "—"
    return f"{row['exchange']}:{row['ticker']}"


def set_watchlist(conn: sqlite3.Connection, issuer_id: str, *, watched: bool) -> None:
    cur = get_issuer(conn, issuer_id)
    secs = list_securities(conn, issuer_id)
    if not secs:
        secs = [create_security(conn, issuer_id=issuer_id)]
    sec_id = secs[0].id
    if watched:
        conn.execute(
            "INSERT OR REPLACE INTO watchlist_item (security_id, added_at) VALUES (?, ?)",
            (sec_id, _now()),
        )
    else:
        for s in secs:
            conn.execute("DELETE FROM watchlist_item WHERE security_id = ?", (s.id,))
    record_event(
        conn,
        action="watchlist.add" if watched else "watchlist.remove",
        entity_type="issuer",
        entity_id=issuer_id,
        summary=f"{'Added' if watched else 'Removed'} {cur.code or issuer_id} watchlist",
    )
    conn.commit()


def is_watchlisted(conn: sqlite3.Connection, issuer_id: str) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM watchlist_item w
        JOIN security s ON s.id = w.security_id
        WHERE s.issuer_id = ? LIMIT 1
        """,
        (issuer_id,),
    ).fetchone()
    return row is not None


def list_watchlist_issuer_ids(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute(
        "SELECT DISTINCT s.issuer_id FROM watchlist_item w JOIN security s ON s.id = w.security_id"
    ).fetchall()
    return {str(r["issuer_id"]) for r in rows}
