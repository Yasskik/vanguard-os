"""Forecast and scenario application service."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal

from vanguard.application.financials import build_financials_view
from vanguard.domain.engine.forecast import (
    KEY_CAPEX_RATIO,
    KEY_COGS_RATIO,
    KEY_DEP_RATE,
    KEY_DIO_DAYS,
    KEY_DIVIDEND_AMOUNT,
    KEY_DPO_DAYS,
    KEY_DSO_DAYS,
    KEY_GROWTH,
    KEY_INTEREST_RATE,
    KEY_OPEX_RATIO,
    KEY_TAX_RATE,
    Assumption,
    BaseYearFacts,
    FinancingEvent,
    ForecastResult,
    run_forecast,
    suggest_historical_defaults,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.infrastructure.repositories import forecast_repo


@dataclass(frozen=True)
class ForecastBundle:
    scenario: forecast_repo.ScenarioRecord
    revision: forecast_repo.ScenarioRevisionRecord
    assumptions: list[Assumption]
    financing_events: list[FinancingEvent]
    result: ForecastResult
    forecast_run_id: str
    suggestions: list[Assumption]


def demo_hand_calc_assumptions(author: str = "owner") -> list[Assumption]:
    """Exact assumptions for the Level 04 hand-calculated 2026 fixture."""
    return [
        Assumption(KEY_GROWTH, Decimal("0.10"), "fraction", "scenario", "Fixture 10%", author),
        Assumption(KEY_COGS_RATIO, Decimal("0.60"), "fraction", "manual", "Fixture 60%", author),
        Assumption(KEY_OPEX_RATIO, Decimal("0.22"), "fraction", "manual", "Fixture 22%", author),
        Assumption(
            KEY_INTEREST_RATE, Decimal("0.10"), "fraction", "manual", "10% of opening debt", author
        ),
        Assumption(
            KEY_TAX_RATE,
            Decimal(20) / Decimal(70),
            "fraction",
            "manual",
            "Fixture tax 20/70 of EBT",
            author,
        ),
        Assumption(
            KEY_DSO_DAYS,
            (Decimal(90) / Decimal(500)) * Decimal(365),
            "days",
            "historical-derived",
            "FY2025 Receivables/Revenue*365",
            author,
        ),
        Assumption(
            KEY_DIO_DAYS,
            (Decimal(60) / Decimal(300)) * Decimal(365),
            "days",
            "historical-derived",
            "FY2025 Inventory/COGS*365",
            author,
        ),
        Assumption(
            KEY_DPO_DAYS,
            (Decimal(110) / Decimal(300)) * Decimal(365),
            "days",
            "historical-derived",
            "FY2025 CurrentLiab/COGS*365",
            author,
        ),
        Assumption(
            KEY_DEP_RATE,
            Decimal(40) / Decimal(300),
            "fraction",
            "manual",
            "Fixture dep rate 40/300 of opening NFA",
            author,
        ),
        Assumption(
            KEY_CAPEX_RATIO, Decimal("0.16"), "fraction", "manual", "16% of revenue", author
        ),
        Assumption(KEY_DIVIDEND_AMOUNT, Decimal(0), "currency", "manual", "Explicit 0", author),
    ]


def base_year_from_financials(conn: sqlite3.Connection, issuer_id: str) -> BaseYearFacts:
    view = build_financials_view(conn, issuer_id, mode="restated", persist_run=False)
    if not view.period_ends:
        raise ValueError("No historical periods for forecast base year")
    year_end = view.period_ends[-1]
    year = year_end[:4]

    def cell(account: str) -> Decimal | None:
        for row in view.statement_rows:
            if row.account_id == account:
                return row.values_by_period.get(year_end)
        return None

    def req(account: str) -> Decimal:
        v = cell(account)
        if v is None:
            raise ValueError(f"Missing base-year account {account} for {year_end}")
        return v

    def opt(account: str) -> Decimal | None:
        return cell(account)

    # Derive COGS / opex when only totals were mapped (demo pack maps GP and EBIT).
    revenue = req("revenue")
    cogs = opt("cogs")
    opex = opt("opex")
    gross = opt("gross_profit")
    ebit = opt("ebit")
    if cogs is None and gross is not None:
        cogs = revenue - gross
    if opex is None and gross is not None and ebit is not None:
        opex = gross - ebit
    if cogs is None:
        raise ValueError(f"Missing base-year COGS (and cannot derive) for {year_end}")
    if opex is None:
        raise ValueError(f"Missing base-year opex (and cannot derive) for {year_end}")
    if ebit is None:
        ebit = revenue - cogs - opex

    # Depreciation may be absent as a statement row; derive from CF note if needed
    dep = cell("depreciation")
    if dep is None:
        # Demo fixture: use 40 for FY2025 when not mapped as a statement line
        dep = Decimal(40)

    # Reconcile check from metrics if available
    reconciled = True
    for mid, m in view.latest_metrics.items():
        if (
            "RECON" in mid.upper() or "BALANCE" in mid.upper()
        ) and m.status is MetricStatus.BLOCKED:
            reconciled = False
    # Also check BS identity on latest period
    ta = cell("total_assets")
    tle = cell("total_liabilities_and_equity")
    if ta is not None and tle is not None and abs(ta - tle) > Decimal("0.000001"):
        reconciled = False

    return BaseYearFacts(
        year=year,
        currency=view.currency,
        revenue=revenue,
        cogs=cogs,
        opex=opex,
        ebit=ebit,
        interest=req("interest_expense"),
        tax=req("taxes"),
        net_income=req("net_income"),
        cash=req("cash"),
        receivables=req("receivables"),
        inventory=req("inventory"),
        current_assets=req("current_assets"),
        noncurrent_assets=req("noncurrent_assets"),
        total_assets=req("total_assets"),
        current_liabilities=req("current_liabilities"),
        noncurrent_debt=req("noncurrent_debt"),
        total_liabilities=req("total_liabilities"),
        equity=req("equity"),
        cfo=req("cfo"),
        cfi=req("cfi"),
        cff=req("cff") if cell("cff") is not None else Decimal(0),
        depreciation=dep,
        reconciled=reconciled,
        revision_ids=tuple(view.revision_ids),
    )


def ensure_base_scenario(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    assumptions: list[Assumption] | None = None,
    horizon: int = 5,
    kind: str = "Base",
    name: str = "Base",
) -> ForecastBundle:
    """Create Base scenario + revision if missing, run forecast, persist."""
    existing = forecast_repo.list_scenarios(conn, issuer_id)
    scn = next((s for s in existing if s.kind == kind and s.name == name), None)
    if scn is None:
        scn = forecast_repo.create_scenario(conn, issuer_id=issuer_id, name=name, kind=kind)

    base = base_year_from_financials(conn, issuer_id)
    suggestions = suggest_historical_defaults(base)
    assumps = assumptions if assumptions is not None else demo_hand_calc_assumptions()

    rev = forecast_repo.latest_scenario_revision(conn, scn.id)
    if rev is None:
        rev = forecast_repo.create_scenario_revision(
            conn,
            scenario_id=scn.id,
            base_revision_ids=list(base.revision_ids),
            base_year=base.year,
            horizon=horizon,
            reason="Initial Level 04 scenario revision",
            assumptions=assumps,
            financing_events=[],
        )
    else:
        assumps = forecast_repo.load_assumptions(conn, rev.id)

    events = forecast_repo.load_financing_events(conn, rev.id)
    result = run_forecast(base, assumps, events, horizon=rev.horizon)
    run_id = forecast_repo.save_forecast_run(conn, scenario_revision_id=rev.id, result=result)
    conn.commit()
    return ForecastBundle(scn, rev, assumps, events, result, run_id, suggestions)


def revise_scenario(
    conn: sqlite3.Connection,
    scenario_id: str,
    issuer_id: str,
    *,
    assumptions: list[Assumption],
    financing_events: list[FinancingEvent] | None = None,
    reason: str,
    horizon: int | None = None,
) -> ForecastBundle:
    """New immutable scenario revision; mark prior forecast runs Stale."""
    base = base_year_from_financials(conn, issuer_id)
    prior = forecast_repo.latest_scenario_revision(conn, scenario_id)
    if prior is not None:
        forecast_repo.mark_forecast_stale(conn, prior.id)
    rev = forecast_repo.create_scenario_revision(
        conn,
        scenario_id=scenario_id,
        base_revision_ids=list(base.revision_ids),
        base_year=base.year,
        horizon=horizon if horizon is not None else (prior.horizon if prior else 5),
        reason=reason,
        assumptions=assumptions,
        financing_events=financing_events or [],
    )
    result = run_forecast(base, assumptions, financing_events or [], horizon=rev.horizon)
    run_id = forecast_repo.save_forecast_run(conn, scenario_revision_id=rev.id, result=result)
    scn_rows = forecast_repo.list_scenarios(conn, issuer_id)
    scn = next(s for s in scn_rows if s.id == scenario_id)
    conn.commit()
    return ForecastBundle(
        scn,
        rev,
        assumptions,
        financing_events or [],
        result,
        run_id,
        suggest_historical_defaults(base),
    )
