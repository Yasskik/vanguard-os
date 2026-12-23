"""Append-only per-workspace trace storage; verify content before reading or linking."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime

from vanguard.domain.engine.trace import FormulaTrace
from vanguard.infrastructure.db import DatabaseError


def archive(conn: sqlite3.Connection, trace: FormulaTrace) -> str:
    payload = trace.canonical_json()
    digest = trace.digest
    conn.execute(
        "INSERT INTO formula_trace(digest,metric,payload_json,created_at) VALUES (?,?,?,?) "
        "ON CONFLICT(digest) DO NOTHING",
        (digest, trace.metric, payload, datetime.now(UTC).isoformat()),
    )
    if load_payload(conn, digest) != payload:
        raise DatabaseError("Trace archive content mismatch")
    return digest


def load_payload(conn: sqlite3.Connection, digest: str) -> str:
    row = conn.execute(
        "SELECT payload_json FROM formula_trace WHERE digest=?", (digest,)
    ).fetchone()
    if row is None:
        raise DatabaseError("Trace is not present in this workspace")
    payload = str(row[0])
    if hashlib.sha256(payload.encode("utf-8")).hexdigest() != digest:
        raise DatabaseError("Trace digest verification failed")
    return payload


def link(conn: sqlite3.Connection, kind: str, snapshot_id: str, trace: FormulaTrace) -> str:
    digest = archive(conn, trace)
    conn.execute(
        "INSERT INTO formula_trace_link(snapshot_kind,snapshot_id,digest) VALUES (?,?,?) "
        "ON CONFLICT DO NOTHING",
        (kind, snapshot_id, digest),
    )
    return digest


def snapshot_traces(
    conn: sqlite3.Connection, kind: str, snapshot_id: str
) -> list[dict[str, object]]:
    return [
        json.loads(load_payload(conn, row[0]))
        for row in conn.execute(
            "SELECT digest FROM formula_trace_link WHERE snapshot_kind=? AND snapshot_id=? ORDER BY digest",
            (kind, snapshot_id),
        )
    ]


def verify_links(
    conn: sqlite3.Connection, kind: str, snapshot_id: str, expected: list[str]
) -> tuple[str, ...]:
    actual = tuple(
        r[0]
        for r in conn.execute(
            "SELECT digest FROM formula_trace_link WHERE snapshot_kind=? AND snapshot_id=? ORDER BY digest",
            (kind, snapshot_id),
        )
    )
    if actual != tuple(sorted(set(expected))):
        raise DatabaseError("Snapshot trace link mismatch")
    for digest in actual:
        load_payload(conn, digest)
    return actual
