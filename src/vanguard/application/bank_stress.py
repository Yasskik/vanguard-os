"""Application: run and persist educational bank stress cases."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from decimal import Decimal

from vanguard.application.banking import load_bank_facts_from_db
from vanguard.domain.engine.bank_stress import (
    BANK_STRESS_MODEL_VERSION,
    StressBaseFacts,
    StressCaseResult,
    demo_stress_assumptions,
    run_bank_stress,
)
from vanguard.domain.engine.banking import (
    ACCT_CUSTOMER_DEPOSITS,
    ACCT_ELIGIBLE_CAP,
    ACCT_GROSS_LOANS,
    ACCT_NII,
    ACCT_RWA,
    BankFact,
)
from vanguard.domain.engine.trace_adapters import stress_trace
from vanguard.infrastructure.repositories import bank_repo, trace_repo


@dataclass(frozen=True)
class BankStressBundle:
    cases: dict[str, StressCaseResult]
    base: StressBaseFacts
    label: str


def _fact_value(facts: list[BankFact], account_id: str) -> Decimal | None:
    for f in facts:
        if f.account_id == account_id:
            return f.value
    return None


def _fact_meta(facts: list[BankFact], account_id: str) -> tuple[str, str, str]:
    for f in facts:
        if f.account_id == account_id:
            return f.currency, f.period_end, f.source_note
    if facts:
        return facts[0].currency, facts[0].period_end, facts[0].source_note
    return "", "", ""


def build_stress_base(conn: sqlite3.Connection, issuer_id: str) -> StressBaseFacts:
    facts = load_bank_facts_from_db(conn, issuer_id)
    currency, period_end, note = _fact_meta(facts, ACCT_NII)
    return StressBaseFacts(
        net_interest_income=_fact_value(facts, ACCT_NII),
        customer_deposits=_fact_value(facts, ACCT_CUSTOMER_DEPOSITS),
        gross_loans=_fact_value(facts, ACCT_GROSS_LOANS),
        eligible_capital=_fact_value(facts, ACCT_ELIGIBLE_CAP),
        rwa=_fact_value(facts, ACCT_RWA),
        currency=currency or "XTS",
        period_end=period_end,
        source_note=note,
    )


def run_demo_stress_suite(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    persist: bool = True,
) -> BankStressBundle:
    base = build_stress_base(conn, issuer_id)
    cases: dict[str, StressCaseResult] = {}
    for case in ("Base", "Adverse", "Favorable"):
        assumptions = demo_stress_assumptions(case)
        result = run_bank_stress(case, base, assumptions)
        cases[case] = result
        if persist:
            trace_fields = (
                "net_interest_income",
                "fee_income",
                "operating_expense",
                "impairment_charge",
                "pre_tax_profit",
                "tax",
                "net_income",
                "dividends",
                "closing_equity",
                "deposits_closing",
                "roe_avg_equity",
            )
            traces = [stress_trace(result, field) for field in trace_fields]
            rid = bank_repo.save_stress_run(
                conn,
                issuer_id=issuer_id,
                case_name=case,
                status=result.status.value,
                input_hash=result.input_hash,
                model_version=BANK_STRESS_MODEL_VERSION,
                result={
                    k: (str(v) if isinstance(v, Decimal) else v)
                    for k, v in asdict(result).items()
                    if k != "not_modeled"
                }
                | {
                    "not_modeled": list(result.not_modeled),
                    "formula_trace_digests": sorted({trace_repo.archive(conn, t) for t in traces}),
                },
                warnings=list(result.warnings),
                capital_projection_status=result.car_forecast_status,
            )
            for trace in traces:
                trace_repo.link(conn, "bank_stress", rid, trace)
    if persist:
        conn.commit()
    return BankStressBundle(
        cases=cases,
        base=base,
        label="Educational scenario — not a supervisory stress test.",
    )
