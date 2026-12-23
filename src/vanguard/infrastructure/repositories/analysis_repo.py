"""SQLite repository for calculation runs, dossiers, and isolated academy progress."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from vanguard.domain.engine.registry import REGISTRY_VERSION
from vanguard.domain.engine.results import MetricResult
from vanguard.domain.engine.trace import metric_trace
from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.repositories import trace_repo


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class AcademyProgress:
    lesson_id: str
    content_version: str
    attempts: int
    correct: int
    bookmarked: bool
    updated_at: str


@dataclass(frozen=True)
class DossierRecord:
    id: str
    issuer_id: str
    title: str
    author: str
    status: str
    created_at: str


@dataclass(frozen=True)
class DossierVersionRecord:
    id: str
    dossier_id: str
    version_no: int
    coverage_date: str
    thesis: str
    evidence: list[dict[str, str]]
    limitations: str
    conclusion: str
    view_label: str
    revision_ids: list[str]
    snapshot_json: str
    pdf_path: str
    pdf_sha256: str
    manifest_json: str
    created_at: str


def save_calculation_run(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    revision_ids: list[str],
    results: list[MetricResult],
    input_hash: str,
    policy: dict[str, str] | None = None,
) -> str:
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    ts = _now()
    traces = tuple(metric_trace(r) for r in results)
    trace_digests = sorted({trace_repo.archive(conn, t) for t in traces})
    conn.execute(
        """
        INSERT INTO calculation_run (
            id, issuer_id, revision_ids_json, policy_json, registry_version, input_hash, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            issuer_id,
            json.dumps(revision_ids),
            json.dumps({**(policy or {}), "formula_trace_digests": trace_digests}),
            REGISTRY_VERSION,
            input_hash,
            ts,
        ),
    )
    for r in results:
        ops_json = json.dumps(
            [
                {
                    "name": o.name,
                    "account_id": o.account_id,
                    "fact_id": o.fact_id,
                    "revision_id": o.revision_id,
                    "period_end": o.period_end,
                    "value": format(o.value, "f") if o.value is not None else None,
                    "state": o.value_state.value,
                    "locator": o.source_locator,
                }
                for o in r.operands
            ]
        )
        conn.execute(
            """
            INSERT INTO calculation_result (
                id, run_id, metric_id, formula_version, period_end,
                value_text, unit, status, operands_json, warnings_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"res-{uuid.uuid4().hex[:12]}",
                run_id,
                r.metric_id,
                r.formula_version,
                r.period_end,
                format(r.value, "f") if r.value is not None else None,
                r.unit,
                r.status.value,
                ops_json,
                json.dumps(list(r.warnings)),
            ),
        )
    for trace in traces:
        trace_repo.link(conn, "calculation", run_id, trace)
    conn.commit()
    return run_id


def get_academy_progress(conn: sqlite3.Connection, lesson_id: str) -> AcademyProgress:
    r = conn.execute("SELECT * FROM academy_progress WHERE lesson_id = ?", (lesson_id,)).fetchone()
    if r is None:
        return AcademyProgress(
            lesson_id=lesson_id,
            content_version=REGISTRY_VERSION,
            attempts=0,
            correct=0,
            bookmarked=False,
            updated_at="",
        )
    return AcademyProgress(
        lesson_id=str(r["lesson_id"]),
        content_version=str(r["content_version"]),
        attempts=int(r["attempts"]),
        correct=int(r["correct"]),
        bookmarked=bool(r["bookmarked"]),
        updated_at=str(r["updated_at"]),
    )


def record_academy_attempt(
    conn: sqlite3.Connection, lesson_id: str, *, is_correct: bool, answer: str = ""
) -> AcademyProgress:
    conn.execute("SAVEPOINT academy_attempt_write")
    try:
        cur = get_academy_progress(conn, lesson_id)
        ts = _now()
        conn.execute(
            """
            INSERT INTO academy_progress (
                lesson_id, content_version, attempts, correct, bookmarked, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(lesson_id) DO UPDATE SET
                attempts = excluded.attempts,
                correct = excluded.correct,
                updated_at = excluded.updated_at
            """,
            (
                lesson_id,
                REGISTRY_VERSION,
                cur.attempts + 1,
                cur.correct + (1 if is_correct else 0),
                1 if cur.bookmarked else 0,
                ts,
            ),
        )
        conn.execute(
            "INSERT INTO academy_attempt VALUES (?,?,?,?,?,?)",
            (uuid.uuid4().hex, lesson_id, REGISTRY_VERSION, ts, int(is_correct), answer[:100]),
        )
        conn.execute("RELEASE academy_attempt_write")
    except BaseException:
        conn.execute("ROLLBACK TO academy_attempt_write")
        conn.execute("RELEASE academy_attempt_write")
        raise
    return get_academy_progress(conn, lesson_id)


def toggle_academy_bookmark(conn: sqlite3.Connection, lesson_id: str) -> AcademyProgress:
    cur = get_academy_progress(conn, lesson_id)
    ts = _now()
    new_bm = not cur.bookmarked
    conn.execute(
        """
        INSERT INTO academy_progress (
            lesson_id, content_version, attempts, correct, bookmarked, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(lesson_id) DO UPDATE SET
            bookmarked = excluded.bookmarked,
            updated_at = excluded.updated_at
        """,
        (lesson_id, REGISTRY_VERSION, cur.attempts, cur.correct, 1 if new_bm else 0, ts),
    )
    conn.commit()
    return get_academy_progress(conn, lesson_id)


def create_dossier(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    title: str,
    author: str = "",
    status: str = "Draft",
) -> DossierRecord:
    did = f"dos-{uuid.uuid4().hex[:12]}"
    ts = _now()
    conn.execute(
        "INSERT INTO dossier (id, issuer_id, title, author, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (did, issuer_id, title.strip(), author.strip(), status, ts),
    )
    record_event(
        conn,
        action="dossier.create",
        entity_type="dossier",
        entity_id=did,
        summary=f"Created dossier {title.strip()} ({status})",
    )
    conn.commit()
    return DossierRecord(
        id=did,
        issuer_id=issuer_id,
        title=title.strip(),
        author=author.strip(),
        status=status,
        created_at=ts,
    )


def list_dossiers(conn: sqlite3.Connection, issuer_id: str) -> list[DossierRecord]:
    rows = conn.execute(
        "SELECT * FROM dossier WHERE issuer_id = ? ORDER BY created_at DESC", (issuer_id,)
    ).fetchall()
    return [
        DossierRecord(
            id=str(r["id"]),
            issuer_id=str(r["issuer_id"]),
            title=str(r["title"]),
            author=str(r["author"]),
            status=str(r["status"]),
            created_at=str(r["created_at"]),
        )
        for r in rows
    ]


def save_dossier_version(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    coverage_date: str,
    thesis: str,
    evidence: list[dict[str, str]],
    limitations: str,
    conclusion: str,
    view_label: str,
    revision_ids: list[str],
    snapshot_json: str,
    pdf_path: str = "",
    pdf_sha256: str = "",
    manifest_json: str = "{}",
    mark_snapshot: bool = False,
) -> DossierVersionRecord:
    row = conn.execute(
        "SELECT COALESCE(MAX(version_no), 0) FROM dossier_version WHERE dossier_id = ?",
        (dossier_id,),
    ).fetchone()
    next_v = int(row[0]) + 1
    vid = f"dvr-{uuid.uuid4().hex[:12]}"
    ts = _now()
    conn.execute(
        """
        INSERT INTO dossier_version (
            id, dossier_id, version_no, coverage_date, thesis, evidence_json,
            limitations, conclusion, view_label, revision_ids_json, snapshot_json,
            pdf_path, pdf_sha256, manifest_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            vid,
            dossier_id,
            next_v,
            coverage_date,
            thesis,
            json.dumps(evidence, ensure_ascii=False),
            limitations,
            conclusion,
            view_label,
            json.dumps(revision_ids),
            snapshot_json,
            pdf_path,
            pdf_sha256,
            manifest_json,
            ts,
        ),
    )
    if mark_snapshot:
        conn.execute("UPDATE dossier SET status = 'Snapshot' WHERE id = ?", (dossier_id,))
    record_event(
        conn,
        action="dossier.snapshot" if mark_snapshot else "dossier.draft",
        entity_type="dossier_version",
        entity_id=vid,
        summary=f"Dossier {dossier_id} v{next_v} ({'Snapshot' if mark_snapshot else 'Draft'})",
    )
    conn.commit()
    return get_dossier_version(conn, vid)


def _row_to_dv(r: sqlite3.Row) -> DossierVersionRecord:
    return DossierVersionRecord(
        id=str(r["id"]),
        dossier_id=str(r["dossier_id"]),
        version_no=int(r["version_no"]),
        coverage_date=str(r["coverage_date"]),
        thesis=str(r["thesis"]),
        evidence=list(json.loads(str(r["evidence_json"] or "[]"))),
        limitations=str(r["limitations"]),
        conclusion=str(r["conclusion"]),
        view_label=str(r["view_label"]),
        revision_ids=list(json.loads(str(r["revision_ids_json"] or "[]"))),
        snapshot_json=str(r["snapshot_json"]),
        pdf_path=str(r["pdf_path"]),
        pdf_sha256=str(r["pdf_sha256"]),
        manifest_json=str(r["manifest_json"]),
        created_at=str(r["created_at"]),
    )


def get_dossier_version(conn: sqlite3.Connection, version_id: str) -> DossierVersionRecord:
    r = conn.execute("SELECT * FROM dossier_version WHERE id = ?", (version_id,)).fetchone()
    if r is None:
        raise ValueError(f"dossier version not found: {version_id}")
    return _row_to_dv(r)


def list_dossier_versions(conn: sqlite3.Connection, dossier_id: str) -> list[DossierVersionRecord]:
    rows = conn.execute(
        "SELECT * FROM dossier_version WHERE dossier_id = ? ORDER BY version_no DESC",
        (dossier_id,),
    ).fetchall()
    return [_row_to_dv(r) for r in rows]
