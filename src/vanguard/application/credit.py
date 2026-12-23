"""Application services for credit analysis workspace."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import Workbook

from vanguard.application.financials import FinancialsView, build_financials_view
from vanguard.application.forecast import base_year_from_financials, demo_hand_calc_assumptions
from vanguard.domain.engine.credit_dscr import (
    Adjustment,
    CfadsInputs,
    CfadsResult,
    CovenantDef,
    CovenantFlag,
    DscrResult,
    compute_cfads,
    compute_dscr,
    evaluate_covenant,
)
from vanguard.domain.engine.credit_schedule import (
    FacilityTerms,
    ScheduleResult,
    annual_debt_service_by_year,
    build_schedule,
    demo_hypothetical_facility,
)
from vanguard.domain.engine.forecast import run_forecast
from vanguard.domain.engine.results import MetricResult, MetricStatus
from vanguard.infrastructure.export import make_workbook_text_literal, safe_csv_value
from vanguard.infrastructure.repositories import companies_repo, credit_repo

CREDIT_MODEL_VERSION = "1.0.0"

CASE_CFADS_FACTORS: dict[str, Decimal] = {
    "Base": Decimal(1),
    "Adverse": Decimal("0.8"),
    "Favorable": Decimal("1.2"),
}


def _dec(text: str | None) -> Decimal | None:
    if text is None or text == "":
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def validate_decimal_text(text: str, *, field: str, allow_empty: bool = True) -> Decimal | None:
    """Parse owner-entered decimal text. Raises ValueError with a clear message."""
    raw = text.strip()
    if raw == "":
        if allow_empty:
            return None
        raise ValueError(f"{field} is required")
    try:
        return Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{field}: enter a valid number (got {text!r})") from exc


@dataclass(frozen=True)
class PeriodCoverage:
    period_label: str
    cfads: CfadsResult
    dscr: DscrResult
    debt_service: Decimal | None


@dataclass(frozen=True)
class BorrowerCreditMetrics:
    """Level 03 metrics reused for credit, plus derived interest cover and maturities."""

    period_end: str
    currency: str
    liquidity: dict[str, MetricResult]
    leverage: dict[str, MetricResult]
    working_capital: dict[str, MetricResult]
    cash_generation: dict[str, MetricResult]
    interest_cover: Decimal | None
    interest_cover_status: str
    interest_cover_note: str
    debt_maturities: tuple[tuple[str, Decimal | None], ...]


@dataclass(frozen=True)
class CreditChartSeries:
    title: str
    categories: tuple[str, ...]
    values: tuple[Decimal | None, ...]
    unit: str
    series_name: str = ""


@dataclass(frozen=True)
class CreditCharts:
    loan_balance: CreditChartSeries
    debt_maturities: CreditChartSeries
    dscr_path: CreditChartSeries
    cash_vs_debt: tuple[CreditChartSeries, CreditChartSeries]


@dataclass(frozen=True)
class CreditWorkspaceBundle:
    issuer_id: str
    issuer_code: str
    issuer_name: str
    model_type: str
    available: bool
    unavailable_reason: str
    dossier: credit_repo.DossierRecord | None
    facility: credit_repo.FacilityRecord | None
    schedule: ScheduleResult | None
    coverage: tuple[PeriodCoverage, ...]
    covenants: tuple[CovenantFlag, ...]
    adverse_note: str
    sample_mode: bool
    lending_label: str
    case_name: str = "Base"
    borrower_metrics: BorrowerCreditMetrics | None = None
    charts: CreditCharts | None = None
    refinances: tuple[dict[str, str], ...] = ()
    adjustments: tuple[dict[str, str], ...] = ()
    fees: tuple[dict[str, str], ...] = ()
    rate_path: tuple[dict[str, str], ...] = ()
    custom_cfads_factor: Decimal | None = None


def facility_terms_from_record(
    fac: credit_repo.FacilityRecord,
    *,
    rate_path: tuple[tuple[int, Decimal], ...] = (),
    periodic_fee: Decimal | None = None,
    upfront_fee: Decimal | None = None,
) -> FacilityTerms:
    return FacilityTerms(
        principal=_dec(fac.principal_text),
        currency=fac.currency,
        draw_date=fac.draw_date,
        instalments=fac.instalments,
        frequency=fac.frequency,  # type: ignore[arg-type]
        rate_type=fac.rate_type,
        annual_rate=_dec(fac.annual_rate_text),
        rate_basis=fac.rate_basis,
        amortization_type=fac.amortization_type,  # type: ignore[arg-type]
        balloon=_dec(fac.balloon_text),
        grace_periods=fac.grace_periods,
        rounding_mode=fac.rounding_mode,  # type: ignore[arg-type]
        source_or_rationale=fac.source_or_rationale,
        rate_path=rate_path,
        periodic_fee=periodic_fee,
        upfront_fee=upfront_fee,
    )


def ensure_demo_credit_dossier(
    conn: sqlite3.Connection, issuer_id: str
) -> credit_repo.DossierRecord:
    """Create labelled hypothetical DEMO-CORP dossier + facility if missing."""
    existing = credit_repo.list_dossiers_for_issuer(conn, issuer_id)
    if existing:
        return existing[0]
    terms = demo_hypothetical_facility()
    dossier = credit_repo.create_dossier(
        conn,
        issuer_id=issuer_id,
        lending_label="Hypothetical",
        purpose="Educational working-capital facility (synthetic demo)",
        currency=terms.currency,
        collateral_notes="None entered (demo)",
        seniority="Senior unsecured (assumed for demo)",
        borrower_profile="Cedar Sample Manufacturing — synthetic educational borrower",
        author="demo",
    )
    credit_repo.create_facility(
        conn,
        dossier_id=dossier.id,
        name="Demo hypothetical term loan",
        principal_text=str(terms.principal),
        currency=terms.currency,
        draw_date=terms.draw_date,
        instalments=terms.instalments,
        frequency=terms.frequency,
        rate_type=terms.rate_type,
        annual_rate_text=str(terms.annual_rate),
        amortization_type=terms.amortization_type,
        grace_periods=0,
        rounding_mode="none",
        source_or_rationale=terms.source_or_rationale,
    )
    credit_repo.add_adjustment(
        conn,
        dossier_id=dossier.id,
        period_label="2026",
        amount_text="5",
        description="owner illustrative add-back",
        source="plan demo",
        rationale="educational",
        recurrence="one-off",
        author="demo",
    )
    credit_repo.add_covenant(
        conn,
        dossier_id=dossier.id,
        name="Minimum DSCR",
        metric="DSCR",
        operator=">=",
        threshold_text="1.25",
        source="Demo loan agreement (synthetic)",
        source_date="2025-12-31",
    )
    conn.commit()
    return dossier


def _forecast_year_cfads(
    conn: sqlite3.Connection, issuer_id: str
) -> dict[str, tuple[Decimal, Decimal, Decimal]]:
    """Return year -> (cfo, interest, capex) from Level 04 hand-calc forecast."""
    base = base_year_from_financials(conn, issuer_id)
    result = run_forecast(base, demo_hand_calc_assumptions(), [], horizon=5)
    out: dict[str, tuple[Decimal, Decimal, Decimal]] = {}
    if base.cfo is not None and base.interest is not None:
        hist_capex = (
            abs(base.cfi) if base.cfi is not None and base.cfi < 0 else (base.cfi or Decimal(0))
        )
        out[base.year] = (base.cfo, base.interest, hist_capex)
    for y in result.years:
        if y.cfo is None or y.interest is None or y.capex is None:
            continue
        out[y.year] = (y.cfo, y.interest, y.capex)
    return out


def _case_factor(case_name: str, custom_cfads_factor: Decimal | None) -> tuple[Decimal, str]:
    if case_name == "Custom":
        factor = custom_cfads_factor if custom_cfads_factor is not None else Decimal(1)
        return (
            factor,
            (
                f"Custom case scales CFADS by {factor} (owner-entered). "
                "Debt service held fixed for fixed-rate loan with no refinance entered."
            ),
        )
    factor = CASE_CFADS_FACTORS.get(case_name, Decimal(1))
    if case_name == "Base":
        return factor, "Base case uses linked Level 04 forecast CFADS."
    if case_name == "Adverse":
        return (
            factor,
            (
                "Adverse case holds debt service fixed because the loan is fixed-rate "
                "and no refinancing is entered. CFADS scaled by 0.8."
            ),
        )
    if case_name == "Favorable":
        return (
            factor,
            (
                "Favorable case scales CFADS by 1.2. Debt service held fixed for fixed-rate "
                "loan with no refinance entered."
            ),
        )
    return factor, f"Case: {case_name}"


def _interest_cover_from_view(view: FinancialsView) -> tuple[Decimal | None, str, str]:
    if not view.period_ends:
        return None, "N/A", "No statement periods"
    pe = view.period_ends[-1]
    ebit: Decimal | None = None
    interest: Decimal | None = None
    for row in view.statement_rows:
        if row.account_id == "ebit":
            ebit = row.values_by_period.get(pe)
        elif row.account_id == "interest_expense":
            interest = row.values_by_period.get(pe)
    if ebit is None or interest is None:
        return None, "N/A", "Missing EBIT or interest expense → interest cover N/A"
    if interest == 0:
        return None, "N/A", "Interest expense is zero → interest cover N/A"
    return ebit / interest, "Ready", f"EBIT / interest ({pe})"


def _debt_maturities_from_schedule(
    schedule: ScheduleResult | None,
) -> tuple[tuple[str, Decimal | None], ...]:
    if schedule is None or not schedule.lines:
        return ()
    by_year: dict[str, Decimal] = {}
    for ln in schedule.lines:
        year = ln.payment_date[:4] if ln.payment_date else f"P{ln.period_index}"
        amt = ln.principal + ln.balloon
        by_year[year] = by_year.get(year, Decimal(0)) + amt
    return tuple((y, by_year[y]) for y in sorted(by_year))


def build_borrower_credit_metrics(
    conn: sqlite3.Connection,
    issuer_id: str,
    schedule: ScheduleResult | None,
) -> BorrowerCreditMetrics | None:
    try:
        view = build_financials_view(conn, issuer_id, mode="restated", persist_run=False)
    except Exception:  # noqa: BLE001
        return None
    pe = view.period_ends[-1] if view.period_ends else ""
    lm = view.latest_metrics

    def pick(*ids: str) -> dict[str, MetricResult]:
        return {mid: lm[mid] for mid in ids if mid in lm}

    ic_val, ic_status, ic_note = _interest_cover_from_view(view)
    return BorrowerCreditMetrics(
        period_end=pe,
        currency=view.currency,
        liquidity=pick("FS.CURRENT_RATIO", "FS.QUICK_RATIO"),
        leverage=pick("FS.DEBT_TO_EQUITY", "FS.LIAB_TO_EQUITY"),
        working_capital=pick("FS.NWC", "FS.OPERATING_NWC"),
        cash_generation=pick("FS.CASH_CONVERSION", "FS.ROA", "FS.ROE"),
        interest_cover=ic_val,
        interest_cover_status=ic_status,
        interest_cover_note=ic_note,
        debt_maturities=_debt_maturities_from_schedule(schedule),
    )


def build_credit_charts(
    schedule: ScheduleResult | None,
    coverage: tuple[PeriodCoverage, ...],
    maturities: tuple[tuple[str, Decimal | None], ...],
) -> CreditCharts:
    if schedule and schedule.lines:
        bal_cats = tuple(ln.payment_date or f"P{ln.period_index}" for ln in schedule.lines)
        bal_vals = tuple(ln.closing for ln in schedule.lines)
    else:
        bal_cats, bal_vals = (), ()
    loan_balance = CreditChartSeries(
        title="Loan balance over time",
        categories=bal_cats,
        values=bal_vals,
        unit="currency",
        series_name="Closing balance",
    )
    mat_cats = tuple(y for y, _ in maturities)
    mat_vals = tuple(v for _, v in maturities)
    debt_maturities = CreditChartSeries(
        title="Debt maturities by year",
        categories=mat_cats,
        values=mat_vals,
        unit="currency",
        series_name="Principal + balloon",
    )
    dscr_cats = tuple(pc.period_label for pc in coverage)
    dscr_vals = tuple(pc.dscr.unadjusted_dscr for pc in coverage)
    dscr_path = CreditChartSeries(
        title="DSCR path (unadjusted)",
        categories=dscr_cats,
        values=dscr_vals,
        unit="x",
        series_name="DSCR unadj",
    )
    cfads_series = CreditChartSeries(
        title="Cash vs debt service",
        categories=dscr_cats,
        values=tuple(pc.cfads.unadjusted for pc in coverage),
        unit="currency",
        series_name="CFADS unadj",
    )
    ds_series = CreditChartSeries(
        title="Cash vs debt service",
        categories=dscr_cats,
        values=tuple(pc.debt_service for pc in coverage),
        unit="currency",
        series_name="Debt service",
    )
    return CreditCharts(
        loan_balance=loan_balance,
        debt_maturities=debt_maturities,
        dscr_path=dscr_path,
        cash_vs_debt=(cfads_series, ds_series),
    )


def _empty_bundle(
    issuer: object,
    *,
    available: bool,
    reason: str,
    sample_mode: bool,
    case_name: str,
) -> CreditWorkspaceBundle:
    return CreditWorkspaceBundle(
        issuer_id=getattr(issuer, "id", ""),
        issuer_code=getattr(issuer, "code", "") or "",
        issuer_name=getattr(issuer, "legal_name_en", ""),
        model_type=getattr(issuer, "model_type", ""),
        available=available,
        unavailable_reason=reason,
        dossier=None,
        facility=None,
        schedule=None,
        coverage=(),
        covenants=(),
        adverse_note="",
        sample_mode=sample_mode,
        lending_label="Hypothetical",
        case_name=case_name,
    )


def build_credit_workspace(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    sample_mode: bool = True,
    seed_demo: bool = True,
    case_name: str = "Base",
    adverse_cfads_factor: Decimal | None = None,
    custom_cfads_factor: Decimal | None = None,
) -> CreditWorkspaceBundle:
    issuer = companies_repo.get_issuer(conn, issuer_id)
    if issuer is None:
        raise ValueError(f"unknown issuer {issuer_id}")
    if issuer.model_type == "bank":
        return _empty_bundle(
            issuer,
            available=False,
            reason="Credit analysis of banks is not designed in Level 06",
            sample_mode=sample_mode,
            case_name=case_name,
        )

    if seed_demo and issuer.code == "DEMO-CORP":
        ensure_demo_credit_dossier(conn, issuer.id)

    dossiers = credit_repo.list_dossiers_for_issuer(conn, issuer.id)
    if not dossiers:
        return _empty_bundle(
            issuer,
            available=True,
            reason="",
            sample_mode=sample_mode,
            case_name=case_name,
        )

    dossier = dossiers[0]
    facilities = credit_repo.list_facilities(conn, dossier.id)
    facility = facilities[0] if facilities else None
    rate_rows: list[dict[str, str]] = []
    fee_rows: list[dict[str, str]] = []
    schedule: ScheduleResult | None = None
    ds_by_year: dict[str, Decimal] = {}
    if facility is not None:
        rate_rows = credit_repo.list_rate_path(conn, facility.id)
        fee_rows = credit_repo.list_fees(conn, facility.id)
        rate_path = tuple(
            (int(r["period_index"]), d)
            for r in rate_rows
            if (d := _dec(r["annual_rate_text"])) is not None
        )
        periodic_fee: Decimal | None = None
        upfront_fee: Decimal | None = None
        for fr in fee_rows:
            amt = _dec(fr["amount_text"])
            if fr["kind"] == "periodic" and amt is not None:
                periodic_fee = amt
            if fr["kind"] == "upfront" and amt is not None:
                upfront_fee = amt
        schedule = build_schedule(
            facility_terms_from_record(
                facility,
                rate_path=rate_path,
                periodic_fee=periodic_fee,
                upfront_fee=upfront_fee,
            )
        )
        if schedule.status in {MetricStatus.READY, MetricStatus.QUALIFIED}:
            ds_by_year = annual_debt_service_by_year(schedule)

    adj_rows = credit_repo.list_adjustments(conn, dossier.id)
    adjustments = [
        Adjustment(
            amount=_dec(a["amount_text"]) or Decimal(0),
            description=a["description"],
            source=a["source"],
            rationale=a["rationale"],
            recurrence=a["recurrence"],
            author=a["author"],
            period_label=a["period_label"],
        )
        for a in adj_rows
        if _dec(a["amount_text"]) is not None
    ]

    if case_name == "Adverse" and adverse_cfads_factor is not None:
        factor = adverse_cfads_factor
        case_note = (
            "Adverse case holds debt service fixed because the loan is fixed-rate "
            "and no refinancing is entered."
        )
    else:
        factor, case_note = _case_factor(case_name, custom_cfads_factor)
        if facility is not None and facility.rate_type != "fixed" and case_name != "Base":
            case_note = (
                f"{case_name} case: variable-rate loan — use the entered rate path; "
                "do not assume a silent refinance."
            )

    cfads_map = _forecast_year_cfads(conn, issuer.id)
    coverage: list[PeriodCoverage] = []
    years = sorted(set(list(ds_by_year.keys()) + list(cfads_map.keys())))
    for year in years:
        if year not in cfads_map:
            continue
        cfo, interest, capex = cfads_map[year]
        if factor != 1:
            cfo = cfo * factor
        cf = compute_cfads(
            CfadsInputs(
                cfo=cfo,
                interest=interest,
                capex=capex,
                currency=dossier.currency or "XTS",
                period_label=year,
                source="forecast" if year > "2025" else "historical",
            ),
            adjustments,
        )
        if year in ds_by_year:
            ds_amt: Decimal | None = ds_by_year[year]
            missing = False
        else:
            ds_amt = None
            missing = True
        dscr = compute_dscr(
            cf,
            ds_amt,
            periods_match=True,
            debt_service_missing=missing,
            debt_service_currency=facility.currency if facility else dossier.currency,
        )
        coverage.append(PeriodCoverage(year, cf, dscr, ds_amt))

    cov_flags: list[CovenantFlag] = []
    for c in credit_repo.list_covenants(conn, dossier.id):
        cdef = CovenantDef(
            name=c["name"],
            metric=c["metric"],
            operator=c["operator"],
            threshold=_dec(c["threshold_text"]),
            source=c["source"],
            source_date=c["source_date"],
        )
        actual = None
        for pc in coverage:
            if pc.dscr.unadjusted_dscr is not None:
                actual = pc.dscr.unadjusted_dscr
                if pc.period_label == "2026":
                    break
        cov_flags.append(evaluate_covenant(cdef, actual))

    coverage_t = tuple(coverage)
    metrics = build_borrower_credit_metrics(conn, issuer.id, schedule)
    maturities = metrics.debt_maturities if metrics else _debt_maturities_from_schedule(schedule)
    charts = build_credit_charts(schedule, coverage_t, maturities)
    refinances = tuple(credit_repo.list_refinances(conn, dossier.id))

    return CreditWorkspaceBundle(
        issuer_id=issuer.id,
        issuer_code=issuer.code or "",
        issuer_name=issuer.legal_name_en,
        model_type=issuer.model_type,
        available=True,
        unavailable_reason="",
        dossier=dossier,
        facility=facility,
        schedule=schedule,
        coverage=coverage_t,
        covenants=tuple(cov_flags),
        adverse_note=case_note,
        sample_mode=sample_mode,
        lending_label=dossier.lending_label,
        case_name=case_name,
        borrower_metrics=metrics,
        charts=charts,
        refinances=refinances,
        adjustments=tuple(adj_rows),
        fees=tuple(fee_rows),
        rate_path=tuple(rate_rows),
        custom_cfads_factor=custom_cfads_factor,
    )


def persist_credit_run(
    conn: sqlite3.Connection, bundle: CreditWorkspaceBundle, case_name: str = "Base"
) -> str:
    if bundle.dossier is None:
        raise ValueError("no dossier")
    payload: dict[str, object] = {
        "lending_label": bundle.lending_label,
        "case": case_name,
        "schedule": None,
        "coverage": [],
    }
    if bundle.schedule is not None:
        payload["schedule"] = {
            "status": bundle.schedule.status.value,
            "lines": [
                {
                    "period": ln.period_index,
                    "date": ln.payment_date,
                    "opening": str(ln.opening),
                    "interest": str(ln.interest),
                    "principal": str(ln.principal),
                    "balloon": str(ln.balloon),
                    "debt_service": str(ln.debt_service),
                    "closing": str(ln.closing),
                }
                for ln in bundle.schedule.lines
            ],
            "input_hash": bundle.schedule.input_hash,
        }
    cov_list: list[dict[str, object]] = []
    for pc in bundle.coverage:
        cov_list.append(
            {
                "period": pc.period_label,
                "cfads_unadj": str(pc.cfads.unadjusted)
                if pc.cfads.unadjusted is not None
                else None,
                "cfads_adj": str(pc.cfads.adjusted) if pc.cfads.adjusted is not None else None,
                "debt_service": str(pc.debt_service) if pc.debt_service is not None else None,
                "dscr_unadj": str(pc.dscr.unadjusted_dscr)
                if pc.dscr.unadjusted_dscr is not None
                else None,
                "dscr_adj": str(pc.dscr.adjusted_dscr)
                if pc.dscr.adjusted_dscr is not None
                else None,
                "status": pc.dscr.status.value,
            }
        )
    payload["coverage"] = cov_list
    ih = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    status = "Ready"
    if (
        bundle.schedule
        and bundle.schedule.status is MetricStatus.BLOCKED
        or any(pc.dscr.status is MetricStatus.BLOCKED for pc in bundle.coverage)
    ):
        status = "Blocked"
    elif any(pc.dscr.status is MetricStatus.QUALIFIED for pc in bundle.coverage):
        status = "Qualified"
    rid = credit_repo.save_credit_run(
        conn,
        dossier_id=bundle.dossier.id,
        case_name=case_name,
        status=status,
        input_hash=ih,
        model_version=CREDIT_MODEL_VERSION,
        result=payload,
        warnings=list(bundle.schedule.warnings) if bundle.schedule else [],
    )
    conn.commit()
    return rid


def _trace_rows(bundle: CreditWorkspaceBundle) -> list[list[str]]:
    rows: list[list[str]] = [
        ["lending_label", "section", "period", "field", "value", "unit", "note"]
    ]
    label = bundle.lending_label
    rows.append([label, "meta", "", "case", bundle.case_name, "", bundle.adverse_note])
    if bundle.dossier is not None:
        rows.append([label, "meta", "", "owner_verdict", bundle.dossier.owner_verdict, "", ""])
    if bundle.schedule:
        for ln in bundle.schedule.lines:
            rows.append(
                [
                    label,
                    "schedule",
                    ln.payment_date,
                    "debt_service",
                    str(ln.debt_service),
                    bundle.dossier.currency if bundle.dossier else "",
                    ln.note,
                ]
            )
            rows.append([label, "schedule", ln.payment_date, "closing", str(ln.closing), "", ""])
    for pc in bundle.coverage:
        rows.append(
            [label, "cfads", pc.period_label, "unadjusted", str(pc.cfads.unadjusted), "", ""]
        )
        rows.append([label, "cfads", pc.period_label, "adjusted", str(pc.cfads.adjusted), "", ""])
        rows.append(
            [
                label,
                "dscr",
                pc.period_label,
                "unadjusted",
                str(pc.dscr.unadjusted_dscr),
                "x",
                pc.dscr.status.value,
            ]
        )
        rows.append(
            [label, "dscr", pc.period_label, "adjusted", str(pc.dscr.adjusted_dscr), "x", ""]
        )
    return rows


def export_credit_trace_csv(path: Path, bundle: CreditWorkspaceBundle) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([[safe_csv_value(v) for v in row] for row in _trace_rows(bundle)])


def export_credit_trace_xlsx(path: Path, bundle: CreditWorkspaceBundle) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "credit_trace"
    for row in _trace_rows(bundle):
        ws.append(row)
    ws2 = wb.create_sheet("borrower_metrics")
    ws2.append(["lending_label", "group", "metric", "value", "status", "period"])
    label = bundle.lending_label
    bm = bundle.borrower_metrics
    if bm is not None:
        for group, mapping in (
            ("liquidity", bm.liquidity),
            ("leverage", bm.leverage),
            ("working_capital", bm.working_capital),
            ("cash_generation", bm.cash_generation),
        ):
            for mid, m in mapping.items():
                ws2.append([label, group, mid, m.format_display(), m.status.value, bm.period_end])
        ws2.append(
            [
                label,
                "coverage",
                "interest_cover",
                str(bm.interest_cover) if bm.interest_cover is not None else "N/A",
                bm.interest_cover_status,
                bm.period_end,
            ]
        )
        for year, amt in bm.debt_maturities:
            ws2.append(
                [
                    label,
                    "maturity",
                    year,
                    str(amt) if amt is not None else "N/A",
                    "Ready" if amt is not None else "N/A",
                    year,
                ]
            )
    make_workbook_text_literal(wb)
    wb.save(path)


def memo_preview_text(bundle: CreditWorkspaceBundle, owner_verdict: str = "") -> str:
    """Short plain-text preview of memo contents for the Memo sub-tab."""
    lines = [
        f"Credit memo preview — {bundle.issuer_name} ({bundle.issuer_code})",
        f"Label: {bundle.lending_label}",
        f"Case: {bundle.case_name}",
        f"Scenario note: {bundle.adverse_note}",
        "",
    ]
    if bundle.facility:
        f = bundle.facility
        lines += [
            f"Facility: {f.name}",
            f"Principal: {f.principal_text} {f.currency}",
            f"Rate: {f.annual_rate_text} ({f.rate_type}) · {f.amortization_type}",
            f"Source: {f.source_or_rationale}",
            "",
        ]
    lines.append("Coverage (DSCR unadj / adj):")
    for pc in bundle.coverage:
        u = pc.dscr.unadjusted_dscr
        a = pc.dscr.adjusted_dscr
        u_s = f"{u.quantize(Decimal('0.01'))}x" if u is not None else "N/A"
        a_s = f"{a.quantize(Decimal('0.01'))}x" if a is not None else "N/A"
        lines.append(f"  {pc.period_label}: {u_s} / {a_s} [{pc.dscr.status.value}]")
    lines.append("")
    lines.append("Covenants:")
    if not bundle.covenants:
        lines.append("  No covenant threshold entered")
    for c in bundle.covenants:
        lines.append(f"  {c.name}: {c.status} — {c.note}")
    lines.append("")
    verdict = (
        owner_verdict.strip()
        or (bundle.dossier.owner_verdict if bundle.dossier else "")
        or "No owner verdict entered yet."
    )
    lines.append("Owner verdict:")
    lines.append(f"  {verdict}")
    lines.append("")
    lines.append("Exports: PDF + CSV + XLSX (lending_label on every row).")
    lines.append("No approve/decline · no probability of default · educational analysis.")
    return "\n".join(lines)
