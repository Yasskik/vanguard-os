"""Append-only portfolio persistence. Callers own the enclosing SQLite transaction."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, fields, replace
from uuid import uuid4

from vanguard.domain.engine.market import decimal_value, iso_day
from vanguard.domain.engine.portfolio import Event, Instrument, Portfolio, replay
from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.repositories import market_repo


def _insert(conn: sqlite3.Connection, table: str, obj: object) -> None:
    # Only internal dataclass types and literal table names reach this helper.
    names = [f.name for f in fields(obj)]  # type: ignore[arg-type]
    conn.execute(
        f"INSERT INTO {table} ({','.join(names)}) VALUES ({','.join('?' for _ in names)})",
        tuple(getattr(obj, name) for name in names),
    )


def workspace_kind(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT value FROM workspace_meta WHERE key='kind'").fetchone()
    if row is None or row[0] not in ("demo", "real"):
        raise ValueError("Workspace kind not initialized")
    return str(row[0])


def create_portfolio(conn: sqlite3.Connection, item: Portfolio) -> Portfolio:
    item.validate()
    if item.workspace_kind != workspace_kind(conn):
        raise ValueError("Portfolio must match workspace kind")
    item = replace(item, id=item.id or uuid4().hex)
    _insert(conn, "portfolio", item)
    record_event(
        conn,
        action="portfolio.create",
        entity_type="portfolio",
        entity_id=item.id,
        summary="Created portfolio with immutable WAC policy",
    )
    return item


def get_portfolio(conn: sqlite3.Connection, portfolio_id: str) -> Portfolio:
    row = conn.execute("SELECT * FROM portfolio WHERE id=?", (portfolio_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown portfolio")
    obj = Portfolio(**dict(row))
    if obj.workspace_kind != workspace_kind(conn):
        raise ValueError("Portfolio/workspace type mismatch")
    return obj


def list_portfolios(conn: sqlite3.Connection) -> list[Portfolio]:
    return [
        Portfolio(**dict(r))
        for r in conn.execute(
            "SELECT * FROM portfolio WHERE workspace_kind=? ORDER BY name,id",
            (workspace_kind(conn),),
        )
    ]


def register_instrument(conn: sqlite3.Connection, item: Instrument) -> None:
    get_portfolio(conn, item.portfolio_id)
    item.validate()
    row = conn.execute(
        "SELECT archived_at FROM security WHERE id=?", (item.security_id,)
    ).fetchone()
    if row is None or row[0] is not None:
        raise ValueError("Select an active existing security")
    if item.price_series_id:
        s = market_repo.get_series(conn, item.price_series_id)
        if (
            s.security_id != item.security_id
            or s.kind != "price"
            or s.currency != item.currency
            or s.denomination != item.regime
            or s.basis != "unadjusted"
        ):
            raise ValueError(
                "Price series must match security, unadjusted basis, currency and regime"
            )
    _insert(conn, "portfolio_instrument", item)
    record_event(
        conn,
        action="portfolio.instrument.register",
        entity_type="portfolio",
        entity_id=item.portfolio_id,
        summary="Registered cash equity / ETF",
    )


def instruments(conn: sqlite3.Connection, portfolio_id: str) -> list[Instrument]:
    get_portfolio(conn, portfolio_id)
    return [
        Instrument(**dict(r))
        for r in conn.execute(
            "SELECT * FROM portfolio_instrument WHERE portfolio_id=? ORDER BY security_id",
            (portfolio_id,),
        )
    ]


def events(conn: sqlite3.Connection, portfolio_id: str, as_of: str | None = None) -> list[Event]:
    get_portfolio(conn, portfolio_id)
    if as_of is None:
        rows = conn.execute(
            "SELECT * FROM portfolio_event WHERE portfolio_id=? ORDER BY effective,sequence,id",
            (portfolio_id,),
        )
    else:
        iso_day(as_of)
        rows = conn.execute(
            "SELECT * FROM portfolio_event WHERE portfolio_id=? AND effective<=? ORDER BY effective,sequence,id",
            (portfolio_id, as_of),
        )
    return [Event(**dict(r)) for r in rows]


def preview_event(conn: sqlite3.Connection, item: Event, *, today: str) -> tuple[Event, bool]:
    portfolio = get_portfolio(conn, item.portfolio_id)
    iso_day(today)
    if iso_day(item.effective) > iso_day(today):
        raise ValueError("Future ledger event rejected")
    item = replace(item, id=item.id or uuid4().hex)
    item.structural_validate()
    row = conn.execute("SELECT * FROM portfolio_event WHERE id=?", (item.id,)).fetchone()
    if row is not None:
        if Event(**dict(row)) == item:
            return item, False
        raise ValueError("Conflicting stable event ID")
    # Validate all existing events, including later dates invalidated by a correction.
    replay(
        portfolio,
        instruments(conn, item.portfolio_id),
        events(conn, item.portfolio_id) + [item],
        as_of=today,
    )
    return item, True


def post_event(conn: sqlite3.Connection, item: Event, *, today: str) -> Event:
    item, new = preview_event(conn, item, today=today)
    if new:
        _insert(conn, "portfolio_event", item)
        record_event(
            conn,
            action="portfolio.event.post",
            entity_type="portfolio_event",
            entity_id=item.id,
            summary=f"{item.kind} / {item.state}",
        )
    return item


@dataclass(frozen=True)
class BoundaryRecord:
    id: str
    portfolio_id: str
    event_id: str
    before_text: str
    after_text: str
    source: str


def add_boundary(conn: sqlite3.Connection, item: BoundaryRecord) -> BoundaryRecord:
    from vanguard.domain.engine.portfolio import EXTERNAL

    get_portfolio(conn, item.portfolio_id)
    row = conn.execute(
        "SELECT * FROM portfolio_event WHERE id=? AND portfolio_id=?",
        (item.event_id, item.portfolio_id),
    ).fetchone()
    if row is None or row["kind"] not in EXTERNAL or row["state"] != "Verified":
        raise ValueError("Flow boundary requires verified external cash event")
    if (
        decimal_value(item.before_text) <= 0
        or decimal_value(item.after_text) <= 0
        or not item.source.strip()
    ):
        raise ValueError("Positive exact before/after NAV and source required")
    item = replace(item, id=item.id or uuid4().hex)
    _insert(conn, "portfolio_flow_boundary", item)
    return item


def boundaries(conn: sqlite3.Connection, portfolio_id: str) -> dict[str, BoundaryRecord]:
    get_portfolio(conn, portfolio_id)
    return {
        r["event_id"]: BoundaryRecord(**dict(r))
        for r in conn.execute(
            "SELECT * FROM portfolio_flow_boundary WHERE portfolio_id=?", (portfolio_id,)
        )
    }


@dataclass(frozen=True)
class Reconciliation:
    id: str
    portfolio_id: str
    effective: str
    kind: str
    key: str
    regime: str
    expected_text: str
    source: str


def add_reconciliation(
    conn: sqlite3.Connection, item: Reconciliation, *, today: str
) -> Reconciliation:
    get_portfolio(conn, item.portfolio_id)
    if (
        iso_day(item.effective) > iso_day(today)
        or decimal_value(item.expected_text) < 0
        or not item.source.strip()
        or not item.key.strip()
    ):
        raise ValueError("Dated nonnegative statement amount and source required")
    if item.kind == "holding":
        if (
            item.key not in {i.security_id for i in instruments(conn, item.portfolio_id)}
            or item.regime
        ):
            raise ValueError("Select registered security; no denomination on unit count")
    elif item.kind == "cash":
        if not item.regime:
            raise ValueError("Cash regime required")
    else:
        raise ValueError("Unknown reconciliation type")
    item = replace(item, id=item.id or uuid4().hex)
    _insert(conn, "portfolio_reconciliation", item)
    return item


def reconciliations(conn: sqlite3.Connection, portfolio_id: str) -> list[Reconciliation]:
    get_portfolio(conn, portfolio_id)
    return [
        Reconciliation(**dict(r))
        for r in conn.execute(
            "SELECT * FROM portfolio_reconciliation WHERE portfolio_id=? ORDER BY effective,id",
            (portfolio_id,),
        )
    ]


@dataclass(frozen=True)
class Snapshot:
    id: str
    portfolio_id: str
    as_of: str
    body_json: str
    sha256: str


def save_snapshot(
    conn: sqlite3.Connection, portfolio_id: str, as_of: str, data: dict[str, object]
) -> Snapshot:
    get_portfolio(conn, portfolio_id)
    iso_day(as_of)
    body = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(body.encode()).hexdigest()
    item = Snapshot(uuid4().hex, portfolio_id, as_of, body, digest)
    _insert(conn, "portfolio_snapshot", item)
    record_event(
        conn,
        action="portfolio.snapshot.create",
        entity_type="portfolio_snapshot",
        entity_id=item.id,
        summary="Immutable report snapshot",
    )
    return item


def snapshots(conn: sqlite3.Connection, portfolio_id: str) -> list[Snapshot]:
    get_portfolio(conn, portfolio_id)
    items = [
        Snapshot(**dict(r))
        for r in conn.execute(
            "SELECT * FROM portfolio_snapshot WHERE portfolio_id=? ORDER BY as_of,id",
            (portfolio_id,),
        )
    ]
    if any(hashlib.sha256(i.body_json.encode()).hexdigest() != i.sha256 for i in items):
        raise ValueError("Portfolio snapshot integrity mismatch")
    return items
