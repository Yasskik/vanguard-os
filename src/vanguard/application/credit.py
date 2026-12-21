"""Application services for credit analysis workspace."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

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
from vanguard.domain.engine.results import MetricStatus
from vanguard.infrastructure.repositories import companies_repo, credit_repo

CREDIT_MODEL_VERSION = "1.0.0"


def _dec(text: str | None) -> Decimal | None:
    if text is None or text == "":
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


@dataclass(frozen=True)
class PeriodCoverage:
    period_label: str
    cfads: CfadsResult
    dscr: DscrResult
    debt_service: Decimal | None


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


def facility_terms_from_record(fac: credit_repo.FacilityRecord) -> FacilityTerms:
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
    # Demo illustrative adjustment for 2026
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
    # Optional demo covenant with source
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
    # Historical 2025 from base
    if base.cfo is not None and base.interest is not None:
        # Capex from historical: use absolute of CFI if positive investment, else from facts
        hist_capex = (
            abs(base.cfi) if base.cfi is not None and base.cfi < 0 else (base.cfi or Decimal(0))
        )
        # For DEMO-CORP 2025: cfi=-80 so capex=80
        out[base.year] = (base.cfo, base.interest, hist_capex)
    for y in result.years:
        if y.cfo is None or y.interest is None or y.capex is None:
            continue
        out[y.year] = (y.cfo, y.interest, y.capex)
    return out


def build_credit_workspace(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    sample_mode: bool = True,
    seed_demo: bool = True,
    case_name: str = "Base",
    adverse_cfads_factor: Decimal | None = None,
) -> CreditWorkspaceBundle:
    issuer = companies_repo.get_issuer(conn, issuer_id)
    if issuer is None:
        raise ValueError(f"unknown issuer {issuer_id}")
    if issuer.model_type == "bank":
        return CreditWorkspaceBundle(
            issuer_id=issuer.id,
            issuer_code=issuer.code or "",
            issuer_name=issuer.legal_name_en,
            model_type=issuer.model_type,
            available=False,
            unavailable_reason="Credit analysis of banks is not designed in Level 06",
            dossier=None,
            facility=None,
            schedule=None,
            coverage=(),
            covenants=(),
            adverse_note="",
            sample_mode=sample_mode,
            lending_label="Hypothetical",
        )

    if seed_demo and issuer.code == "DEMO-CORP":
        ensure_demo_credit_dossier(conn, issuer.id)

    dossiers = credit_repo.list_dossiers_for_issuer(conn, issuer.id)
    if not dossiers:
        return CreditWorkspaceBundle(
            issuer_id=issuer.id,
            issuer_code=issuer.code or "",
            issuer_name=issuer.legal_name_en,
            model_type=issuer.model_type,
            available=True,
            unavailable_reason="",
            dossier=None,
            facility=None,
            schedule=None,
            coverage=(),
            covenants=(),
            adverse_note="",
            sample_mode=sample_mode,
            lending_label="Hypothetical",
        )

    dossier = dossiers[0]
    facilities = credit_repo.list_facilities(conn, dossier.id)
    facility = facilities[0] if facilities else None
    schedule: ScheduleResult | None = None
    ds_by_year: dict[str, Decimal] = {}
    if facility is not None:
        schedule = build_schedule(facility_terms_from_record(facility))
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

    cfads_map = _forecast_year_cfads(conn, issuer.id)
    coverage: list[PeriodCoverage] = []
    factor = (
        adverse_cfads_factor
        if case_name == "Adverse" and adverse_cfads_factor is not None
        else Decimal(1)
    )
    adverse_note = ""
    if case_name == "Adverse":
        if facility is not None and facility.rate_type == "fixed":
            adverse_note = (
                "Adverse case holds debt service fixed because the loan is fixed-rate "
                "and no refinancing is entered."
            )
        else:
            adverse_note = "Adverse case requires a modelled rate path for variable-rate loans."

    # Prefer loan years; also show historical base year
    years = sorted(set(list(ds_by_year.keys()) + list(cfads_map.keys())))
    for year in years:
        if year not in cfads_map:
            continue
        cfo, interest, capex = cfads_map[year]
        if factor != 1:
            cfo = cfo * factor
            # Keep interest/capex as-is for this educational adverse illustration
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
        # Evaluate against first Ready DSCR year (2026 preferred)
        actual = None
        for pc in coverage:
            if pc.dscr.unadjusted_dscr is not None:
                actual = pc.dscr.unadjusted_dscr
                if pc.period_label == "2026":
                    break
        cov_flags.append(evaluate_covenant(cdef, actual))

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
        coverage=tuple(coverage),
        covenants=tuple(cov_flags),
        adverse_note=adverse_note,
        sample_mode=sample_mode,
        lending_label=dossier.lending_label,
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


def export_credit_trace_csv(path: Path, bundle: CreditWorkspaceBundle) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["lending_label", "section", "period", "field", "value", "unit", "note"])
        label = bundle.lending_label
        if bundle.schedule:
            for ln in bundle.schedule.lines:
                w.writerow(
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
                w.writerow([label, "schedule", ln.payment_date, "closing", str(ln.closing), "", ""])
        for pc in bundle.coverage:
            w.writerow(
                [label, "cfads", pc.period_label, "unadjusted", str(pc.cfads.unadjusted), "", ""]
            )
            w.writerow(
                [label, "cfads", pc.period_label, "adjusted", str(pc.cfads.adjusted), "", ""]
            )
            w.writerow(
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
            w.writerow(
                [label, "dscr", pc.period_label, "adjusted", str(pc.dscr.adjusted_dscr), "x", ""]
            )
