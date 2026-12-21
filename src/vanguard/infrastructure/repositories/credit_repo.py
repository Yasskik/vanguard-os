"""SQLite repository for credit dossiers, facilities, runs and snapshots."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


@dataclass(frozen=True)
class DossierRecord:
    id: str
    issuer_id: str
    lending_label: str
    purpose: str
    currency: str
    collateral_notes: str
    seniority: str
    borrower_profile: str
    author: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class FacilityRecord:
    id: str
    dossier_id: str
    name: str
    principal_text: str | None
    currency: str
    draw_date: str
    instalments: int | None
    frequency: str
    rate_type: str
    annual_rate_text: str | None
    rate_basis: str
    amortization_type: str
    balloon_text: str | None
    grace_periods: int
    rounding_mode: str
    source_or_rationale: str
    revision_no: int
    created_at: str


def create_dossier(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    lending_label: str = "Hypothetical",
    purpose: str = "",
    currency: str = "",
    collateral_notes: str = "",
    seniority: str = "",
    borrower_profile: str = "",
    author: str = "owner",
) -> DossierRecord:
    did = _uid("cd")
    now = _now()
    conn.execute(
        """INSERT INTO credit_dossier (
            id, issuer_id, lending_label, purpose, currency, collateral_notes,
            seniority, borrower_profile, author, created_at, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            did,
            issuer_id,
            lending_label,
            purpose,
            currency,
            collateral_notes,
            seniority,
            borrower_profile,
            author,
            now,
            now,
        ),
    )
    return get_dossier(conn, did)  # type: ignore[return-value]


def get_dossier(conn: sqlite3.Connection, dossier_id: str) -> DossierRecord | None:
    r = conn.execute("SELECT * FROM credit_dossier WHERE id = ?", (dossier_id,)).fetchone()
    if r is None:
        return None
    return DossierRecord(
        id=str(r["id"]),
        issuer_id=str(r["issuer_id"]),
        lending_label=str(r["lending_label"]),
        purpose=str(r["purpose"]),
        currency=str(r["currency"]),
        collateral_notes=str(r["collateral_notes"]),
        seniority=str(r["seniority"]),
        borrower_profile=str(r["borrower_profile"]),
        author=str(r["author"]),
        created_at=str(r["created_at"]),
        updated_at=str(r["updated_at"]),
    )


def list_dossiers_for_issuer(conn: sqlite3.Connection, issuer_id: str) -> list[DossierRecord]:
    rows = conn.execute(
        "SELECT * FROM credit_dossier WHERE issuer_id = ? ORDER BY created_at", (issuer_id,)
    ).fetchall()
    out: list[DossierRecord] = []
    for r in rows:
        out.append(
            DossierRecord(
                id=str(r["id"]),
                issuer_id=str(r["issuer_id"]),
                lending_label=str(r["lending_label"]),
                purpose=str(r["purpose"]),
                currency=str(r["currency"]),
                collateral_notes=str(r["collateral_notes"]),
                seniority=str(r["seniority"]),
                borrower_profile=str(r["borrower_profile"]),
                author=str(r["author"]),
                created_at=str(r["created_at"]),
                updated_at=str(r["updated_at"]),
            )
        )
    return out


def create_facility(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    name: str = "Facility",
    principal_text: str | None = None,
    currency: str = "",
    draw_date: str = "",
    instalments: int | None = None,
    frequency: str = "annual",
    rate_type: str = "fixed",
    annual_rate_text: str | None = None,
    rate_basis: str = "nominal_div_m",
    amortization_type: str = "equal_principal",
    balloon_text: str | None = None,
    grace_periods: int = 0,
    rounding_mode: str = "none",
    source_or_rationale: str = "",
) -> FacilityRecord:
    fid = _uid("cf")
    now = _now()
    conn.execute(
        """INSERT INTO credit_facility (
            id, dossier_id, name, principal_text, currency, draw_date, instalments,
            frequency, rate_type, annual_rate_text, rate_basis, amortization_type,
            balloon_text, grace_periods, rounding_mode, source_or_rationale, revision_no, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?)""",
        (
            fid,
            dossier_id,
            name,
            principal_text,
            currency,
            draw_date,
            instalments,
            frequency,
            rate_type,
            annual_rate_text,
            rate_basis,
            amortization_type,
            balloon_text,
            grace_periods,
            rounding_mode,
            source_or_rationale,
            now,
        ),
    )
    return get_facility(conn, fid)  # type: ignore[return-value]


def get_facility(conn: sqlite3.Connection, facility_id: str) -> FacilityRecord | None:
    r = conn.execute("SELECT * FROM credit_facility WHERE id = ?", (facility_id,)).fetchone()
    if r is None:
        return None
    return FacilityRecord(
        id=str(r["id"]),
        dossier_id=str(r["dossier_id"]),
        name=str(r["name"]),
        principal_text=r["principal_text"],
        currency=str(r["currency"]),
        draw_date=str(r["draw_date"]),
        instalments=int(r["instalments"]) if r["instalments"] is not None else None,
        frequency=str(r["frequency"]),
        rate_type=str(r["rate_type"]),
        annual_rate_text=r["annual_rate_text"],
        rate_basis=str(r["rate_basis"]),
        amortization_type=str(r["amortization_type"]),
        balloon_text=r["balloon_text"],
        grace_periods=int(r["grace_periods"]),
        rounding_mode=str(r["rounding_mode"]),
        source_or_rationale=str(r["source_or_rationale"]),
        revision_no=int(r["revision_no"]),
        created_at=str(r["created_at"]),
    )


def list_facilities(conn: sqlite3.Connection, dossier_id: str) -> list[FacilityRecord]:
    rows = conn.execute(
        "SELECT id FROM credit_facility WHERE dossier_id = ? ORDER BY created_at", (dossier_id,)
    ).fetchall()
    out: list[FacilityRecord] = []
    for r in rows:
        f = get_facility(conn, str(r["id"]))
        if f is not None:
            out.append(f)
    return out


def add_adjustment(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    period_label: str,
    amount_text: str,
    description: str,
    source: str,
    rationale: str,
    recurrence: str = "one-off",
    author: str = "owner",
    scenario_revision_id: str | None = None,
) -> str:
    aid = _uid("ca")
    conn.execute(
        """INSERT INTO credit_adjustment (
            id, dossier_id, scenario_revision_id, period_label, amount_text, description,
            source, rationale, recurrence, author, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            aid,
            dossier_id,
            scenario_revision_id,
            period_label,
            amount_text,
            description,
            source,
            rationale,
            recurrence,
            author,
            _now(),
        ),
    )
    return aid


def list_adjustments(conn: sqlite3.Connection, dossier_id: str) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT * FROM credit_adjustment WHERE dossier_id = ? ORDER BY created_at", (dossier_id,)
    ).fetchall()
    return [
        {
            "id": str(r["id"]),
            "period_label": str(r["period_label"]),
            "amount_text": str(r["amount_text"] or ""),
            "description": str(r["description"]),
            "source": str(r["source"]),
            "rationale": str(r["rationale"]),
            "recurrence": str(r["recurrence"]),
            "author": str(r["author"]),
        }
        for r in rows
    ]


def add_covenant(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    name: str,
    metric: str = "DSCR",
    operator: str = ">=",
    threshold_text: str | None = None,
    source: str = "",
    source_date: str = "",
) -> str:
    cid = _uid("cc")
    conn.execute(
        """INSERT INTO credit_covenant (
            id, dossier_id, name, metric, operator, threshold_text, source, source_date
        ) VALUES (?,?,?,?,?,?,?,?)""",
        (cid, dossier_id, name, metric, operator, threshold_text, source, source_date),
    )
    return cid


def list_covenants(conn: sqlite3.Connection, dossier_id: str) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT * FROM credit_covenant WHERE dossier_id = ?", (dossier_id,)
    ).fetchall()
    return [
        {
            "id": str(r["id"]),
            "name": str(r["name"]),
            "metric": str(r["metric"]),
            "operator": str(r["operator"]),
            "threshold_text": str(r["threshold_text"] or ""),
            "source": str(r["source"]),
            "source_date": str(r["source_date"]),
        }
        for r in rows
    ]


def save_credit_run(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    case_name: str,
    status: str,
    input_hash: str,
    model_version: str,
    result: dict[str, object],
    warnings: list[str],
    scenario_revision_id: str | None = None,
    forecast_run_id: str | None = None,
    stale: bool = False,
) -> str:
    rid = _uid("cr")
    conn.execute(
        """INSERT INTO credit_run (
            id, dossier_id, scenario_revision_id, forecast_run_id, case_name, status,
            input_hash, model_version, result_json, warnings_json, stale, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            rid,
            dossier_id,
            scenario_revision_id,
            forecast_run_id,
            case_name,
            status,
            input_hash,
            model_version,
            json.dumps(result),
            json.dumps(warnings),
            1 if stale else 0,
            _now(),
        ),
    )
    return rid


def mark_credit_runs_stale(conn: sqlite3.Connection, dossier_id: str) -> int:
    cur = conn.execute(
        "UPDATE credit_run SET stale = 1, status = 'Stale' WHERE dossier_id = ? AND stale = 0",
        (dossier_id,),
    )
    return int(cur.rowcount)


def save_credit_snapshot(
    conn: sqlite3.Connection,
    *,
    dossier_id: str,
    lending_label: str,
    run_id: str | None,
    assumptions: dict[str, object],
    as_of: str,
    pdf_path: str,
    csv_path: str,
    xlsx_path: str,
    sha256: str,
    model_version: str,
    registry_version: str,
) -> str:
    sid = _uid("cs")
    conn.execute(
        """INSERT INTO credit_snapshot (
            id, dossier_id, run_id, lending_label, assumptions_json, as_of,
            pdf_path, csv_path, xlsx_path, sha256, model_version, registry_version, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            sid,
            dossier_id,
            run_id,
            lending_label,
            json.dumps(assumptions),
            as_of,
            pdf_path,
            csv_path,
            xlsx_path,
            sha256,
            model_version,
            registry_version,
            _now(),
        ),
    )
    return sid
