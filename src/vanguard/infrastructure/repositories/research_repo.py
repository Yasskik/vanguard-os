"""Immutable research versions and byte-preserved report artifacts."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.repositories.portfolio_repo import workspace_kind


def canonical(obj: object) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class Version:
    id: str
    thesis_id: str
    version_no: int
    coverage_date: str
    review_date: str
    title: str
    status: str
    body_json: str
    sha256: str
    created_at: str

    def data(self) -> dict[str, Any]:
        if digest(self.body_json.encode()) != self.sha256:
            raise ValueError("Research snapshot integrity mismatch")
        data = json.loads(self.body_json)
        if not isinstance(data, dict):
            raise TypeError("Invalid report body")
        return data


def get(conn: sqlite3.Connection, version_id: str) -> Version:
    row = conn.execute(
        """SELECT v.* FROM thesis_version v JOIN thesis t ON t.id=v.thesis_id
                           WHERE v.id=? AND t.workspace_kind=?""",
        (version_id, workspace_kind(conn)),
    ).fetchone()
    if row is None:
        raise ValueError("Research version not found in this workspace")
    v = Version(**dict(row))
    v.data()
    return v


def versions(conn: sqlite3.Connection) -> list[Version]:
    rows = conn.execute(
        """SELECT v.id FROM thesis_version v JOIN thesis t ON t.id=v.thesis_id
                           WHERE t.workspace_kind=? ORDER BY v.created_at DESC,v.version_no DESC""",
        (workspace_kind(conn),),
    )
    return [get(conn, r["id"]) for r in rows]


def save(
    conn: sqlite3.Connection,
    *,
    thesis_id: str | None,
    kind: str,
    subject_id: str,
    title: str,
    coverage_date: str,
    review_date: str,
    status: str,
    data: dict[str, object],
    reason: str,
) -> Version:
    ws = workspace_kind(conn)
    ts = now()
    if thesis_id:
        r = conn.execute("SELECT * FROM thesis WHERE id=?", (thesis_id,)).fetchone()
        if r is None or (r["kind"], r["subject_id"], r["workspace_kind"]) != (kind, subject_id, ws):
            raise ValueError("Thesis subject/workspace mismatch")
        if not reason.strip():
            raise ValueError("Revision reason is required when creating a new version")
    else:
        thesis_id = uuid4().hex
        conn.execute("INSERT INTO thesis VALUES (?,?,?,?,?)", (thesis_id, ws, kind, subject_id, ts))
    n = conn.execute(
        "SELECT COALESCE(MAX(version_no),0)+1 FROM thesis_version WHERE thesis_id=?", (thesis_id,)
    ).fetchone()[0]
    body = canonical(data)
    if len(body.encode()) > 12 * 1024 * 1024:
        raise ValueError("Research snapshot too large; select fewer records")
    v = Version(
        uuid4().hex,
        thesis_id,
        n,
        coverage_date,
        review_date,
        title,
        status,
        body,
        digest(body.encode()),
        ts,
    )
    conn.execute(
        "INSERT INTO thesis_version VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            v.id,
            v.thesis_id,
            v.version_no,
            v.coverage_date,
            v.review_date,
            v.title,
            v.status,
            v.body_json,
            v.sha256,
            v.created_at,
        ),
    )
    record_event(
        conn,
        action="thesis.version.create",
        entity_type="thesis",
        entity_id=thesis_id,
        summary=f"Version {n} saved as {status}",
    )
    return v


def store_artifact(conn: sqlite3.Connection, version: Version, kind: str, body: bytes) -> None:
    if get(conn, version.id) != version or len(body) > 32 * 1024 * 1024 or not body:
        raise ValueError("Invalid research artifact")
    conn.execute(
        "INSERT INTO thesis_artifact VALUES (?,?,?,?)", (version.id, kind, body, digest(body))
    )


def artifacts(conn: sqlite3.Connection, v: Version) -> dict[str, bytes]:
    if get(conn, v.id) != v:
        raise ValueError("Version mismatch")
    result = {}
    for r in conn.execute("SELECT * FROM thesis_artifact WHERE version_id=?", (v.id,)):
        if digest(r["body"]) != r["sha256"]:
            raise ValueError("Research artifact integrity mismatch")
        result[str(r["kind"])] = bytes(r["body"])
    return result
