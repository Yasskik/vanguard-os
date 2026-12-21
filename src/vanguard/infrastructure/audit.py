"""Append-only audit event skeleton. Written inside the caller's transaction."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime


def record_event(
    conn: sqlite3.Connection,
    *,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    summary: str | None = None,
) -> str:
    """Insert an audit event. Must be called inside an open transaction."""
    event_id = str(uuid.uuid4())
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Keep summary short and non-sensitive.
    safe = (summary or "")[:200]
    conn.execute(
        "INSERT INTO audit_event (id, occurred_at, action, entity_type, entity_id, summary) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (event_id, now, action, entity_type, entity_id, safe),
    )
    return event_id
