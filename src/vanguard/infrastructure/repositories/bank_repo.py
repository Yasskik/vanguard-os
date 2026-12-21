"""Persistence for bank profile, stress runs, valuation, peers, snapshots."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def upsert_bank_profile(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    institution_variant: str = "conventional_bank",
    mapping_evidence_note: str = "",
    author: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO bank_profile (issuer_id, institution_variant, mapping_evidence_note, author, updated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(issuer_id) DO UPDATE SET
            institution_variant = excluded.institution_variant,
            mapping_evidence_note = excluded.mapping_evidence_note,
            author = excluded.author,
            updated_at = excluded.updated_at
        """,
        (issuer_id, institution_variant, mapping_evidence_note, author, _now()),
    )


def get_bank_profile(conn: sqlite3.Connection, issuer_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM bank_profile WHERE issuer_id = ?", (issuer_id,)).fetchone()
    return dict(row) if row else None


def add_mapping_evidence(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    raw_label: str,
    mapped_account: str,
    evidence_source: str,
    definition: str = "",
    author: str = "",
) -> str:
    mid = _new_id("bme")
    conn.execute(
        """
        INSERT INTO bank_mapping_evidence
            (id, issuer_id, raw_label, mapped_account, evidence_source, definition, author, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (mid, issuer_id, raw_label, mapped_account, evidence_source, definition, author, _now()),
    )
    return mid


def list_mapping_evidence(conn: sqlite3.Connection, issuer_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM bank_mapping_evidence WHERE issuer_id = ? ORDER BY created_at",
        (issuer_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def save_stress_run(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    case_name: str,
    status: str,
    input_hash: str,
    model_version: str,
    result: dict[str, Any],
    warnings: list[str],
    capital_projection_status: str,
    scenario_revision_id: str | None = None,
    base_fact_revision_ids: list[str] | None = None,
) -> str:
    rid = _new_id("bsr")
    conn.execute(
        """
        INSERT INTO bank_stress_run (
            id, issuer_id, scenario_revision_id, case_name, status, input_hash, model_version,
            base_fact_revision_ids_json, result_json, warnings_json, stale,
            capital_projection_status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
        """,
        (
            rid,
            issuer_id,
            scenario_revision_id,
            case_name,
            status,
            input_hash,
            model_version,
            json.dumps(base_fact_revision_ids or []),
            json.dumps(result),
            json.dumps(warnings),
            capital_projection_status,
            _now(),
        ),
    )
    return rid


def save_valuation_input(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    method: str,
    ke: Decimal | None,
    ke_source: str,
    ke_currency: str,
    ke_basis: str,
    ke_date: str,
    g: Decimal | None,
    dividend_forecasts: list[dict[str, Any]],
    ri_inputs: dict[str, Any],
    terminal_assumption: str,
    shares: Decimal | None = None,
    shares_date: str = "",
    price: Decimal | None = None,
    price_date: str = "",
    price_currency: str = "",
    override_reason: str = "",
) -> str:
    vid = _new_id("bvi")
    conn.execute(
        """
        INSERT INTO bank_valuation_input (
            id, issuer_id, method, ke_text, ke_source, ke_currency, ke_basis, ke_date,
            g_text, dividend_forecasts_json, ri_inputs_json, terminal_assumption,
            shares_text, shares_date, price_text, price_date, price_currency,
            override_reason, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            vid,
            issuer_id,
            method,
            str(ke) if ke is not None else None,
            ke_source,
            ke_currency,
            ke_basis,
            ke_date,
            str(g) if g is not None else None,
            json.dumps(dividend_forecasts),
            json.dumps(ri_inputs),
            terminal_assumption,
            str(shares) if shares is not None else None,
            shares_date,
            str(price) if price is not None else None,
            price_date,
            price_currency,
            override_reason,
            _now(),
        ),
    )
    return vid


def save_valuation_run(
    conn: sqlite3.Connection,
    *,
    valuation_input_id: str,
    status: str,
    input_hash: str,
    result: dict[str, Any],
) -> str:
    rid = _new_id("bvr")
    conn.execute(
        """
        INSERT INTO bank_valuation_run
            (id, valuation_input_id, status, input_hash, result_json, stale, created_at)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (rid, valuation_input_id, status, input_hash, json.dumps(result), _now()),
    )
    return rid


def save_snapshot(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    kind: str,
    assumptions: dict[str, Any],
    as_of: str,
    pdf_path: str,
    csv_path: str,
    xlsx_path: str,
    sha256: str,
    model_version: str,
    registry_version: str,
) -> str:
    sid = _new_id("bsnap")
    conn.execute(
        """
        INSERT INTO bank_snapshot (
            id, issuer_id, kind, assumptions_json, as_of, pdf_path, csv_path, xlsx_path,
            sha256, model_version, registry_version, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            sid,
            issuer_id,
            kind,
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


def get_snapshot(conn: sqlite3.Connection, snapshot_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM bank_snapshot WHERE id = ?", (snapshot_id,)).fetchone()
    return dict(row) if row else None
