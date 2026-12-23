"""SQLite repository for scenarios, forecast runs, valuation runs, and snapshots."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from vanguard.domain.engine.forecast import (
    FORECAST_MODEL_VERSION,
    Assumption,
    FinancingEvent,
    ForecastResult,
)
from vanguard.domain.engine.trace_adapters import FORECAST_SPECS, dcf_trace, forecast_trace
from vanguard.domain.engine.valuation import VALUATION_MODEL_VERSION, DcfResult
from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.repositories import trace_repo


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


@dataclass(frozen=True)
class ScenarioRecord:
    id: str
    issuer_id: str
    name: str
    kind: str
    created_at: str


@dataclass(frozen=True)
class ScenarioRevisionRecord:
    id: str
    scenario_id: str
    revision_no: int
    base_revision_ids: list[str]
    base_year: str
    horizon: int
    model_version: str
    reason: str
    created_at: str


def create_scenario(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    name: str,
    kind: str,
) -> ScenarioRecord:
    sid = _uid("scn")
    ts = _now()
    conn.execute(
        "INSERT INTO scenario (id, issuer_id, name, kind, created_at) VALUES (?,?,?,?,?)",
        (sid, issuer_id, name, kind, ts),
    )
    record_event(
        conn,
        action="scenario.create",
        entity_type="scenario",
        entity_id=sid,
        summary=f"{name}/{kind}",
    )
    return ScenarioRecord(sid, issuer_id, name, kind, ts)


def list_scenarios(conn: sqlite3.Connection, issuer_id: str) -> list[ScenarioRecord]:
    rows = conn.execute(
        "SELECT id, issuer_id, name, kind, created_at FROM scenario "
        "WHERE issuer_id = ? ORDER BY created_at",
        (issuer_id,),
    ).fetchall()
    return [ScenarioRecord(*r) for r in rows]


def create_scenario_revision(
    conn: sqlite3.Connection,
    *,
    scenario_id: str,
    base_revision_ids: list[str],
    base_year: str,
    horizon: int = 5,
    reason: str = "",
    assumptions: list[Assumption] | None = None,
    financing_events: list[FinancingEvent] | None = None,
) -> ScenarioRevisionRecord:
    row = conn.execute(
        "SELECT COALESCE(MAX(revision_no), 0) FROM scenario_revision WHERE scenario_id = ?",
        (scenario_id,),
    ).fetchone()
    rev_no = int(row[0]) + 1
    rid = _uid("srev")
    ts = _now()
    conn.execute(
        """
        INSERT INTO scenario_revision (
            id, scenario_id, revision_no, base_revision_ids_json, base_year,
            horizon, model_version, reason, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?)
        """,
        (
            rid,
            scenario_id,
            rev_no,
            json.dumps(base_revision_ids),
            base_year,
            horizon,
            FORECAST_MODEL_VERSION,
            reason,
            ts,
        ),
    )
    for a in assumptions or []:
        conn.execute(
            """
            INSERT INTO assumption (
                id, scenario_revision_id, key, period, value_text, unit, basis,
                source_or_rationale, author
            ) VALUES (?,?,?,?,?,?,?,?,?)
            """,
            (
                _uid("asm"),
                rid,
                a.key,
                a.period,
                None if a.value is None else format(a.value, "f"),
                a.unit,
                a.basis,
                a.source_or_rationale,
                a.author,
            ),
        )
    for e in financing_events or []:
        conn.execute(
            """
            INSERT INTO financing_event (
                id, scenario_revision_id, year, kind, amount_text, rate_text, reason
            ) VALUES (?,?,?,?,?,?,?)
            """,
            (
                _uid("fin"),
                rid,
                e.year,
                e.kind,
                format(e.amount, "f"),
                format(e.rate, "f"),
                e.reason,
            ),
        )
    record_event(
        conn,
        action="scenario.revision",
        entity_type="scenario_revision",
        entity_id=rid,
        summary=f"rev {rev_no}: {reason[:80]}",
    )
    return ScenarioRevisionRecord(
        rid,
        scenario_id,
        rev_no,
        list(base_revision_ids),
        base_year,
        horizon,
        FORECAST_MODEL_VERSION,
        reason,
        ts,
    )


def latest_scenario_revision(
    conn: sqlite3.Connection, scenario_id: str
) -> ScenarioRevisionRecord | None:
    row = conn.execute(
        """
        SELECT id, scenario_id, revision_no, base_revision_ids_json, base_year,
               horizon, model_version, reason, created_at
        FROM scenario_revision WHERE scenario_id = ?
        ORDER BY revision_no DESC LIMIT 1
        """,
        (scenario_id,),
    ).fetchone()
    if not row:
        return None
    return ScenarioRevisionRecord(
        row[0],
        row[1],
        int(row[2]),
        json.loads(row[3]),
        row[4],
        int(row[5]),
        row[6],
        row[7],
        row[8],
    )


def load_assumptions(conn: sqlite3.Connection, revision_id: str) -> list[Assumption]:
    rows = conn.execute(
        """
        SELECT key, period, value_text, unit, basis, source_or_rationale, author
        FROM assumption WHERE scenario_revision_id = ?
        ORDER BY key, period
        """,
        (revision_id,),
    ).fetchall()
    out: list[Assumption] = []
    for key, period, value_text, unit, basis, source, author in rows:
        val = None if value_text is None else Decimal(value_text)
        out.append(Assumption(key, val, unit, basis, source, author, period))
    return out


def load_financing_events(conn: sqlite3.Connection, revision_id: str) -> list[FinancingEvent]:
    rows = conn.execute(
        """
        SELECT year, kind, amount_text, rate_text, reason
        FROM financing_event WHERE scenario_revision_id = ?
        ORDER BY year, kind
        """,
        (revision_id,),
    ).fetchall()
    return [FinancingEvent(y, k, Decimal(a), Decimal(r), reason) for y, k, a, r, reason in rows]


def save_forecast_run(
    conn: sqlite3.Connection,
    *,
    scenario_revision_id: str,
    result: ForecastResult,
) -> str:
    run_id = _uid("frun")
    ts = _now()
    payload = _forecast_to_json(result)
    traces = [forecast_trace(result, y, field) for y in result.years for field in FORECAST_SPECS]
    payload["formula_trace_digests"] = sorted({trace_repo.archive(conn, t) for t in traces})
    conn.execute(
        """
        INSERT INTO forecast_run (
            id, scenario_revision_id, status, input_hash, model_version,
            historical_revision_ids_json, stale, result_json, warnings_json, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        (
            run_id,
            scenario_revision_id,
            result.status.value,
            result.input_hash,
            result.model_version,
            json.dumps(list(result.historical_revision_ids)),
            0,
            json.dumps(payload),
            json.dumps(list(result.warnings)),
            ts,
        ),
    )
    record_event(
        conn,
        action="forecast.run",
        entity_type="forecast_run",
        entity_id=run_id,
        summary=f"{result.status.value} {result.input_hash[:12]}",
    )
    for trace in traces:
        trace_repo.link(conn, "forecast", run_id, trace)
    return run_id


def mark_forecast_stale(conn: sqlite3.Connection, scenario_revision_id: str) -> int:
    cur = conn.execute(
        "UPDATE forecast_run SET stale = 1, status = 'Stale' "
        "WHERE scenario_revision_id = ? AND stale = 0",
        (scenario_revision_id,),
    )
    return int(cur.rowcount)


def save_valuation_input(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    scenario_revision_id: str,
    wacc_text: str | None,
    wacc_source: str,
    wacc_currency: str,
    wacc_basis: str,
    wacc_date: str,
    g_text: str | None,
    terminal_method: str,
    exit_multiple_text: str | None,
    normalize_terminal: bool,
    bridge_json: dict[str, object],
    shares_text: str | None,
    shares_date: str,
    price_text: str | None,
    price_date: str,
    price_currency: str,
) -> str:
    vid = _uid("vin")
    ts = _now()
    conn.execute(
        """
        INSERT INTO valuation_input (
            id, issuer_id, scenario_revision_id, wacc_text, wacc_source, wacc_currency,
            wacc_basis, wacc_date, g_text, terminal_method, exit_multiple_text,
            normalize_terminal, bridge_json, shares_text, shares_date,
            price_text, price_date, price_currency, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            vid,
            issuer_id,
            scenario_revision_id,
            wacc_text,
            wacc_source,
            wacc_currency,
            wacc_basis,
            wacc_date,
            g_text,
            terminal_method,
            exit_multiple_text,
            1 if normalize_terminal else 0,
            json.dumps(bridge_json),
            shares_text,
            shares_date,
            price_text,
            price_date,
            price_currency,
            ts,
        ),
    )
    return vid


def save_valuation_run(
    conn: sqlite3.Connection,
    *,
    valuation_input_id: str,
    forecast_run_id: str,
    result: DcfResult,
) -> str:
    rid = _uid("vrun")
    ts = _now()
    keys = ["wacc", "g", "ev", "eq", "vps", "price", "pv_tv", "comparison"]
    keys += [f"FCFF FY{y}" for y, _ in result.fcff_by_year] + [
        f"PV FCFF FY{y}" for y, _ in result.pv_fcff_by_year
    ]
    traces = [dcf_trace(result, key) for key in keys]
    payload = _dcf_to_json(result)
    payload["formula_trace_digests"] = sorted({trace_repo.archive(conn, t) for t in traces})
    conn.execute(
        """
        INSERT INTO valuation_run (
            id, valuation_input_id, forecast_run_id, status, input_hash,
            result_json, stale, created_at
        ) VALUES (?,?,?,?,?,?,?,?)
        """,
        (
            rid,
            valuation_input_id,
            forecast_run_id,
            result.status.value,
            result.input_hash,
            json.dumps(payload),
            0,
            ts,
        ),
    )
    record_event(
        conn,
        action="valuation.run",
        entity_type="valuation_run",
        entity_id=rid,
        summary=f"{result.status.value} {result.input_hash[:12]}",
    )
    for trace in traces:
        trace_repo.link(conn, "valuation", rid, trace)
    return rid


def save_model_snapshot(
    conn: sqlite3.Connection,
    *,
    kind: str,
    run_id: str,
    issuer_id: str,
    title: str,
    assumptions: dict[str, object],
    result: dict[str, object],
    pdf_path: str = "",
    pdf_sha256: str = "",
    csv_path: str = "",
    xlsx_path: str = "",
    manifest: dict[str, object] | None = None,
) -> str:
    sid = _uid("snap")
    ts = _now()
    conn.execute(
        """
        INSERT INTO model_snapshot (
            id, kind, run_id, issuer_id, title, assumptions_json, result_json,
            pdf_path, pdf_sha256, csv_path, xlsx_path, manifest_json, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            sid,
            kind,
            run_id,
            issuer_id,
            title,
            json.dumps(assumptions),
            json.dumps(result),
            pdf_path,
            pdf_sha256,
            csv_path,
            xlsx_path,
            json.dumps(manifest or {}),
            ts,
        ),
    )
    return sid


def _forecast_to_json(result: ForecastResult) -> dict[str, object]:
    def _n(x: Decimal | None) -> str | None:
        return None if x is None else format(x, "f")

    return {
        "model_version": result.model_version,
        "base_year": result.base_year,
        "horizon": result.horizon,
        "currency": result.currency,
        "status": result.status.value,
        "input_hash": result.input_hash,
        "warnings": list(result.warnings),
        "years": [
            {
                "year": y.year,
                "revenue": _n(y.revenue),
                "cogs": _n(y.cogs),
                "opex": _n(y.opex),
                "ebit": _n(y.ebit),
                "interest": _n(y.interest),
                "ebt": _n(y.ebt),
                "tax": _n(y.tax),
                "net_income": _n(y.net_income),
                "receivables": _n(y.receivables),
                "inventory": _n(y.inventory),
                "payables": _n(y.payables),
                "depreciation": _n(y.depreciation),
                "capex": _n(y.capex),
                "net_fixed_assets": _n(y.net_fixed_assets),
                "debt": _n(y.debt),
                "dividends": _n(y.dividends),
                "equity": _n(y.equity),
                "cash": _n(y.cash),
                "current_assets": _n(y.current_assets),
                "total_assets": _n(y.total_assets),
                "total_liabilities": _n(y.total_liabilities),
                "cfo": _n(y.cfo),
                "cfi": _n(y.cfi),
                "cff": _n(y.cff),
                "delta_nwc": _n(y.delta_nwc),
                "fcff": _n(y.fcff),
                "balance_ok": y.balance_ok,
                "cash_shortfall": y.cash_shortfall,
                "status": y.status.value,
                "warnings": list(y.warnings),
            }
            for y in result.years
        ],
    }


def _dcf_to_json(result: DcfResult) -> dict[str, object]:
    def _n(x: Decimal | None) -> str | None:
        return None if x is None else format(x, "f")

    return {
        "model_version": result.model_version,
        "status": result.status.value,
        "currency": result.currency,
        "wacc": _n(result.wacc),
        "growth": _n(result.growth),
        "enterprise_value": _n(result.enterprise_value),
        "equity_value": _n(result.equity_value),
        "value_per_share": _n(result.value_per_share),
        "tv_used": _n(result.tv_used),
        "tv_method_used": result.tv_method_used,
        "pv_tv": _n(result.pv_tv),
        "fcff_by_year": [[y, _n(v)] for y, v in result.fcff_by_year],
        "pv_fcff_by_year": [[y, _n(v)] for y, v in result.pv_fcff_by_year],
        "price_comparison": _n(result.price_comparison),
        "price_status": result.price_status.value,
        "warnings": list(result.warnings),
        "input_hash": result.input_hash,
        "forecast_hash": result.forecast_hash,
        "valuation_model": VALUATION_MODEL_VERSION,
    }
