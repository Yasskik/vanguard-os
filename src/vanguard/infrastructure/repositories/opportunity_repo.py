"""Append-only opportunity snapshots in the selected workspace; verify exact archived bytes."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from vanguard.domain.engine.opportunity import MODEL_VERSION, Comparison, Evaluation, canonical
from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.db import DatabaseError
from vanguard.infrastructure.repositories import trace_repo
from vanguard.infrastructure.repositories.portfolio_repo import workspace_kind


def sha(body: str | bytes) -> str:
    return hashlib.sha256(body.encode("utf-8") if isinstance(body, str) else body).hexdigest()


@dataclass(frozen=True)
class Snapshot:
    id: str
    comparison_id: str
    revision_no: int
    title: str
    workspace_kind: str
    model_version: str
    created_at: str
    reason: str
    input_json: str
    input_sha256: str
    evidence_json: str
    evidence_sha256: str
    result_json: str
    result_sha256: str
    trace_digests_json: str

    def data(self) -> dict[str, Any]:
        for payload, digest in (
            (self.input_json, self.input_sha256),
            (self.evidence_json, self.evidence_sha256),
            (self.result_json, self.result_sha256),
        ):
            if sha(payload) != digest:
                raise DatabaseError("Opportunity snapshot digest mismatch")
        result = json.loads(self.result_json)
        if (
            result["input_sha256"] != self.input_sha256
            or result["evidence_sha256"] != self.evidence_sha256
        ):
            raise DatabaseError("Opportunity result source/input association mismatch")
        if result["trace_digests"] != json.loads(self.trace_digests_json):
            raise DatabaseError("Opportunity result trace association mismatch")
        return {
            "id": self.id,
            "comparison_id": self.comparison_id,
            "revision_no": self.revision_no,
            "title": self.title,
            "workspace_kind": self.workspace_kind,
            "model_version": self.model_version,
            "created_at": self.created_at,
            "reason": self.reason,
            "input_sha256": self.input_sha256,
            "evidence_sha256": self.evidence_sha256,
            "result_sha256": self.result_sha256,
            "inputs": json.loads(self.input_json),
            "evidence": json.loads(self.evidence_json),
            "results": result,
        }


def get(conn: sqlite3.Connection, snapshot_id: str) -> Snapshot:
    row = conn.execute(
        """SELECT r.*,c.title,c.workspace_kind,s.result_json,s.result_sha256,s.trace_digests_json
           FROM opportunity_revision r JOIN opportunity_comparison c ON c.id=r.comparison_id
           JOIN opportunity_snapshot s ON s.id=r.id WHERE r.id=? AND c.workspace_kind=?""",
        (snapshot_id, workspace_kind(conn)),
    ).fetchone()
    if row is None:
        raise ValueError("Opportunity snapshot not found in this workspace")
    value = Snapshot(**dict(row))
    data = value.data()
    expected = trace_repo.verify_links(
        conn, "opportunity", value.id, data["results"]["trace_digests"]
    )
    # The embedded traces are canonical exact bytes and are checked against the archive.
    for record in (*data["results"]["rows"], *data["results"]["relative"]):
        for trace in record["traces"]:
            digest = sha(canonical(trace))
            if digest not in expected or trace_repo.load_payload(conn, digest) != canonical(trace):
                raise DatabaseError("Embedded opportunity trace mismatch")
    return value


def list_snapshots(conn: sqlite3.Connection) -> list[tuple[str, str, int, str]]:
    return [
        (r["id"], r["title"], r["revision_no"], r["created_at"])
        for r in conn.execute(
            """SELECT r.id,c.title,r.revision_no,r.created_at FROM opportunity_revision r
               JOIN opportunity_comparison c ON c.id=r.comparison_id
               JOIN opportunity_snapshot s ON s.id=r.id
               WHERE c.workspace_kind=? ORDER BY r.created_at DESC,r.id""",
            (workspace_kind(conn),),
        )
    ]


def save(
    conn: sqlite3.Connection,
    comparison: Comparison,
    evaluation: Evaluation,
    evidence: dict[str, Any],
    *,
    comparison_id: str | None = None,
    reason: str = "Initial comparison",
) -> Snapshot:
    if not conn.in_transaction:
        raise DatabaseError("Opportunity snapshot requires an explicit transaction")
    if not reason.strip() or len(reason) > 500:
        raise ValueError("Revision reason required (maximum 500 characters)")
    ws = workspace_kind(conn)
    now = datetime.now(UTC).isoformat()
    if comparison_id is None:
        comparison_id = uuid4().hex
        conn.execute(
            "INSERT INTO opportunity_comparison VALUES(?,?,?,?)",
            (comparison_id, ws, comparison.title, now),
        )
        revision = 1
    else:
        header = conn.execute(
            "SELECT title,workspace_kind FROM opportunity_comparison WHERE id=?", (comparison_id,)
        ).fetchone()
        if header is None or header["workspace_kind"] != ws:
            raise ValueError("Comparison workspace mismatch")
        if header["title"] != comparison.title:
            raise ValueError("Changed title requires a new comparison")
        revision = (
            int(
                conn.execute(
                    "SELECT MAX(revision_no) FROM opportunity_revision WHERE comparison_id=?",
                    (comparison_id,),
                ).fetchone()[0]
            )
            + 1
        )
    sid = uuid4().hex
    input_json = canonical(comparison)
    if len(input_json.encode("utf-8")) > 2_000_000:
        raise ValueError("Opportunity inputs exceed archive size limit")
    evidence_json = canonical(evidence)
    traces = tuple(t for r in evaluation.rows for t in r.traces) + tuple(
        t for r in evaluation.relative for t in r.traces
    )
    trace_digests = sorted({trace_repo.archive(conn, t) for t in traces})

    def record(row: Any) -> dict[str, Any]:
        # Preserve Level 11 trace canonical serialization (its Decimal strings may use exponents).
        from dataclasses import asdict

        result = asdict(row)
        result["traces"] = [json.loads(t.canonical_json()) for t in row.traces]
        return result

    # Bind input/evidence versions and every captured trace to the frozen results digest.
    results = {
        "input_sha256": sha(input_json),
        "evidence_sha256": sha(evidence_json),
        "rows": [record(r) for r in evaluation.rows],
        "relative": [record(r) for r in evaluation.relative],
        "trace_digests": trace_digests,
    }
    result_json = canonical(results)
    if max(map(len, (input_json, evidence_json, result_json))) > 25_000_000:
        raise ValueError("Opportunity comparison too large")
    conn.execute(
        "INSERT INTO opportunity_revision VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            sid,
            comparison_id,
            revision,
            MODEL_VERSION,
            now,
            reason,
            input_json,
            sha(input_json),
            evidence_json,
            sha(evidence_json),
        ),
    )
    conn.execute(
        "INSERT INTO opportunity_snapshot VALUES(?,?,?,?)",
        (sid, result_json, sha(result_json), canonical(trace_digests)),
    )
    for t in traces:
        trace_repo.link(conn, "opportunity", sid, t)
    record_event(
        conn,
        action="opportunity.snapshot.create",
        entity_type="opportunity_revision",
        entity_id=sid,
        summary="Frozen hypothetical comparison",
    )
    return get(conn, sid)


def artifacts(conn: sqlite3.Connection, snapshot: Snapshot) -> dict[str, bytes]:
    get(conn, snapshot.id)
    out = {}
    for r in conn.execute(
        "SELECT kind,body,sha256 FROM opportunity_artifact WHERE snapshot_id=?", (snapshot.id,)
    ):
        body = bytes(r["body"])
        if sha(body) != r["sha256"]:
            raise DatabaseError("Opportunity report artifact integrity mismatch")
        out[r["kind"]] = body
    if out and set(out) != {"pdf", "csv", "json"}:
        raise DatabaseError("Incomplete frozen opportunity export")
    return out


def store_artifacts(conn: sqlite3.Connection, snapshot: Snapshot, bodies: dict[str, bytes]) -> None:
    if not conn.in_transaction or set(bodies) != {"pdf", "csv", "json"}:
        raise DatabaseError("Full opportunity export requires an explicit transaction")
    if artifacts(conn, snapshot):
        raise DatabaseError("Opportunity artifacts already frozen")
    for kind, body in bodies.items():
        conn.execute(
            "INSERT INTO opportunity_artifact VALUES(?,?,?,?)", (snapshot.id, kind, body, sha(body))
        )
