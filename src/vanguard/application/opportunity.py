"""Resolve local evidence and freeze opportunity comparisons independently of actual holdings."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from typing import Any

from vanguard.domain.engine.opportunity import FX, Asset, Comparison, Evaluation, Input, evaluate
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import market_repo, opportunity_repo


def _valuation(conn: sqlite3.Connection, ref: str) -> dict[str, Any]:
    kind, sep, run_id = ref.partition(":")
    if not sep or kind not in ("valuation", "bank_valuation"):
        raise ValueError("Select an exact corporate or bank valuation revision")
    # Two fixed internal table pairs; never accept arbitrary SQL identifiers.
    query = (
        """SELECT r.*,i.issuer_id,i.price_date,i.price_text,i.price_currency,i.wacc_date AS basis_date
           FROM valuation_run r JOIN valuation_input i ON i.id=r.valuation_input_id WHERE r.id=?"""
        if kind == "valuation"
        else """SELECT r.*,i.issuer_id,i.price_date,i.price_text,i.price_currency,i.ke_date AS basis_date
           FROM bank_valuation_run r JOIN bank_valuation_input i ON i.id=r.valuation_input_id WHERE r.id=?"""
    )
    row = conn.execute(query, (run_id,)).fetchone()
    if row is None:
        raise ValueError("Valuation revision is not present in this workspace")
    data = dict(row)
    data["kind"] = kind
    # Store immutable result payload and source model identity without external paths.
    data["result"] = json.loads(data.pop("result_json"))
    return data


def equity_choices(conn: sqlite3.Connection, issuer_id: str = "") -> list[tuple[str, str, str]]:
    result = []
    for kind, sql in (
        (
            "valuation",
            "SELECT r.id,i.issuer_id,r.status,r.created_at FROM valuation_run r JOIN valuation_input i ON i.id=r.valuation_input_id",
        ),
        (
            "bank_valuation",
            "SELECT r.id,i.issuer_id,r.status,r.created_at FROM bank_valuation_run r JOIN bank_valuation_input i ON i.id=r.valuation_input_id",
        ),
    ):
        for row in conn.execute(sql + " ORDER BY r.created_at DESC"):
            if issuer_id and row["issuer_id"] != issuer_id:
                continue
            for sec in conn.execute(
                """SELECT s.id,i.code,i.legal_name_en,s.share_class FROM security s
                   JOIN issuer i ON i.id=s.issuer_id WHERE s.issuer_id=? AND s.archived_at IS NULL""",
                (row["issuer_id"],),
            ):
                label = f"{sec['code'] or sec['legal_name_en']} · {sec['share_class']} · {row['status']} · {row['created_at'][:10]} · {row['id'][:10]}"
                result.append((label, str(sec["id"]), f"{kind}:{row['id']}"))
    return result


def observation_choices(
    conn: sqlite3.Connection, as_of: str, *, kind: str = "", security_id: str = ""
) -> list[tuple[str, Input]]:
    out = []
    for series in market_repo.list_series(conn):
        if kind and series.kind != kind:
            continue
        if security_id and series.security_id != security_id:
            continue
        for obs in market_repo.observations(conn, series.id, as_of=as_of)[-30:]:
            if obs.verified and obs.value is not None:
                out.append(
                    (
                        f"{series.name} · {obs.observed} · {obs.value} {series.unit} · {obs.id[:8]}",
                        Input(obs.value, obs.source, obs.observed, "Observed", obs.id),
                    )
                )
    return out


def _observe(
    conn: sqlite3.Connection,
    q: Input,
    c: Comparison,
    a: Asset,
    role: str,
    fx: FX | None,
    captured: dict[str, Any],
) -> None:
    if not q.observation_id:
        return
    row = conn.execute(
        "SELECT * FROM research_observation WHERE id=?", (q.observation_id,)
    ).fetchone()
    if row is None:
        raise ValueError(f"{role}: observation not found in this workspace")
    series = market_repo.get_series(conn, row["series_id"])
    obs = next(
        (
            o
            for o in market_repo.observations(conn, series.id, as_of=c.as_of, history=True)
            if o.id == q.observation_id
        ),
        None,
    )
    if (
        obs is None
        or not obs.verified
        or obs.value != q.value
        or obs.observed != q.as_of
        or obs.source != q.source
        or q.kind != "Observed"
    ):
        raise ValueError(f"{role}: source value, date, verification or release mismatch")
    captured[q.observation_id] = {"series": asdict(series), "observation": asdict(obs)}
    current = conn.execute(
        "SELECT id FROM research_observation WHERE series_id=? AND observed=? ORDER BY revision DESC LIMIT 1",
        (series.id, obs.observed),
    ).fetchone()
    if current is None or current[0] != obs.id:
        raise ValueError(f"Stale: {role} observation superseded; select current revision")
    if fx is not None:
        if (
            series.kind,
            series.quote_base,
            series.quote_base_regime,
            series.quote_counter,
            series.quote_counter_regime,
            series.unit,
        ) != (
            "fx",
            c.base_currency,
            c.base_regime,
            a.currency,
            a.regime,
            f"{a.currency}/{c.base_currency}",
        ):
            raise ValueError(f"{role}: observation FX direction/regime/unit incompatible")
    elif role == "Entry price":
        if a.kind == "Equity":
            if (
                series.kind != "price"
                or not a.security_id
                or series.security_id != a.security_id
                or a.unit != "share"
            ):
                raise ValueError(
                    "Entry price: quote must belong to selected security and share unit"
                )
        elif a.kind in ("Gold", "Silver"):
            if series.kind != "commodity":
                raise ValueError(
                    "Entry price: physical metal quote needs a compatible commodity series"
                )
        else:
            raise ValueError("Use explicit owner-sourced entry price for this instrument")
        if (series.currency, series.denomination, series.unit) != (
            a.currency,
            a.regime,
            f"{a.currency}/{a.unit}",
        ):
            raise ValueError("Entry price: currency, denomination or unit incompatible")
    else:
        raise ValueError(
            f"{role}: linked observation unsupported for this field; use explicit rationale"
        )


def analyze(conn: sqlite3.Connection, comparison: Comparison) -> tuple[Evaluation, dict[str, Any]]:
    comparison.validate()
    issues: dict[str, tuple[str, ...]] = {}
    evidence: dict[str, Any] = {}
    for a in comparison.assets:
        errs: list[str] = []
        record: dict[str, Any] = {"observations": {}, "valuation": None}
        try:
            if a.valuation_ref:
                if a.kind != "Equity" or not a.security_id:
                    raise ValueError("Valuation links require an equity security")
                val = _valuation(conn, a.valuation_ref)
                record["valuation"] = val
                sec = conn.execute(
                    "SELECT issuer_id,archived_at FROM security WHERE id=?", (a.security_id,)
                ).fetchone()
                if sec is None or sec["issuer_id"] != val["issuer_id"] or sec["archived_at"]:
                    raise ValueError("Selected valuation does not belong to active security")
                if val["stale"] or val["status"] == "Stale":
                    raise ValueError("Stale: selected valuation has superseded inputs")
                newer = any(
                    x[2] != a.valuation_ref
                    and _valuation(conn, x[2])["created_at"] > val["created_at"]
                    and x[2].split(":")[0] == val["kind"]
                    for x in equity_choices(conn, str(sec["issuer_id"]))
                    if x[1] == a.security_id
                )
                if newer:
                    raise ValueError("Stale: newer valuation available; select revision")
                if val["status"] not in ("Ready", "Qualified"):
                    raise ValueError("Selected valuation is not usable")
                if val["created_at"][:10] > comparison.as_of or (
                    val["basis_date"] and val["basis_date"] > comparison.as_of
                ):
                    raise ValueError("Selected valuation was not available at analysis date")
            elif (
                a.security_id
                and conn.execute(
                    "SELECT id FROM security WHERE id=? AND archived_at IS NULL", (a.security_id,)
                ).fetchone()
                is None
            ):
                raise ValueError("Selected security not present or archived")
        except (ValueError, KeyError) as exc:
            errs.append(str(exc))
        # Verify the exact selected immutable local observations and reject incompatible uses.
        fields: list[tuple[str, Input, FX | None]] = [
            ("Entry price", a.entry_price, None),
            ("Entry fee", a.entry_fee, None),
            ("Entry premium", a.entry_premium, None),
        ]
        for label, item in (("Face value", a.face), ("Yield context", a.benchmark_yield)):
            if item is not None:
                fields.append((label, item, None))
        if a.entry_fx is not None:
            fields.append(("Entry FX", a.entry_fx.rate, a.entry_fx))
        for scenario in a.scenarios:
            fields.extend(
                (f"{scenario.name} {label}", item, None)
                for label, item in (
                    ("terminal price", scenario.exit_price),
                    ("exit fee", scenario.exit_fee),
                    ("tax", scenario.tax),
                )
            )
            if scenario.exit_fx is not None:
                fields.append(
                    (f"{scenario.name} terminal FX", scenario.exit_fx.rate, scenario.exit_fx)
                )
            if scenario.term_interest is not None:
                fields.append((f"{scenario.name} interest", scenario.term_interest, None))
            for flow in scenario.cashflows:
                fields.append((flow.label, flow.amount, None))
                if flow.fx is not None:
                    fields.append((f"{flow.label} FX", flow.fx.rate, flow.fx))
        for role, item, fx in fields:
            try:
                _observe(conn, item, comparison, a, role, fx, record["observations"])
            except (ValueError, KeyError) as exc:
                errs.append(str(exc))
        # Inflation is an explicit matching cumulative scenario assumption rather than a live CPI rate.
        if any(item is not None and item.observation_id for item in comparison.inflation):
            errs.append(
                "Inflation requires explicit matching cumulative horizon assumption, not a single linked observation"
            )
        evidence[a.id] = record
        if errs:
            issues[a.id] = tuple(errs)
    return evaluate(comparison, issues), evidence


def freeze(
    conn: sqlite3.Connection,
    comparison: Comparison,
    *,
    comparison_id: str | None = None,
    reason: str = "Initial comparison",
) -> opportunity_repo.Snapshot:
    with transaction(conn):
        result, evidence = analyze(conn, comparison)
        return opportunity_repo.save(
            conn, comparison, result, evidence, comparison_id=comparison_id, reason=reason
        )
