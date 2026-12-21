"""Unit tests for Level 03 pure Decimal calculation engine, golden cases, and Academy."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from vanguard.domain.academy import check_exercise_answer, get_lesson, list_lessons
from vanguard.domain.amount import ValueState
from vanguard.domain.engine.metrics import (
    compute_all_metrics,
    compute_profit_to_cash_bridge,
    compute_working_capital_bridge,
)
from vanguard.domain.engine.periods import PeriodBundle
from vanguard.domain.engine.registry import FORMULA_REGISTRY, REGISTRY_VERSION
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.facts import FactRecord, PeriodRecord, RevisionStatus, StatementRevision


def _fact(
    acct: str,
    val: str | None,
    *,
    currency: str = "USD",
    state: ValueState = ValueState.ENTERED,
) -> FactRecord:
    return FactRecord(
        id=f"f-{acct}",
        revision_id="rev-1",
        account_id=acct,
        raw_label=acct,
        value_text=val,
        value_state=state,
        scale=1,
        currency=currency,
        denomination="units",
        source_id="src-1",
        source_locator=f"row:{acct}",
        mapping_version="1.1",
        notes="",
    )


def _bundle(
    period_end: str,
    values: dict[str, str | None],
    *,
    currency: str = "USD",
    scope: str = "consolidated",
    basis: str = "as-reported",
    period_type: str = "annual",
    rev_id: str = "rev-1",
    states: dict[str, ValueState] | None = None,
) -> PeriodBundle:
    st_map = states or {}
    facts: list[FactRecord] = []
    for k, v in values.items():
        st = st_map.get(k, ValueState.ENTERED if v is not None else ValueState.MISSING)
        facts.append(_fact(k, v, currency=currency, state=st))
    yr = int(period_end[:4])
    per = PeriodRecord(
        id=f"per-{period_end}",
        issuer_id="iss-1",
        period_start=f"{yr}-01-01",
        period_end=period_end,
        period_type=period_type,
        scope=scope,
        basis=basis,
    )
    rev = StatementRevision(
        id=rev_id,
        period_id=per.id,
        source_id="src-1",
        revision_no=1,
        status=RevisionStatus.READY,
        reason="test",
        supersedes_id=None,
        created_at="2026-01-01T00:00:00Z",
    )
    return PeriodBundle(period=per, revision=rev, facts=tuple(facts))


def test_registry_has_14_metrics_and_lessons() -> None:
    assert REGISTRY_VERSION == "1.5.0"
    fs = [k for k in FORMULA_REGISTRY if k.startswith("FS.")]
    corp = [k for k in FORMULA_REGISTRY if k.startswith("CORP.")]
    bank = [k for k in FORMULA_REGISTRY if k.startswith("BANK.")]
    credit = [k for k in FORMULA_REGISTRY if k.startswith("CREDIT.")]
    assert len(fs) == 14
    assert len(corp) == 4
    assert len(bank) == 8
    assert len(credit) == 3
    assert len(FORMULA_REGISTRY) == 45
    assert len(list_lessons()) == 45
    roe = get_lesson("FS.ROE")
    ok = check_exercise_answer("FS.ROE", roe.exercise_expected)
    assert ok.correct is True
    bad = check_exercise_answer("FS.ROE", "999999")
    assert bad.correct is False


def test_golden_cases_g001_to_g007_rules() -> None:
    golden_path = Path("/workspace/vanguard-intake/fixtures/golden_cases.json")
    if golden_path.is_file():
        data = json.loads(golden_path.read_text(encoding="utf-8"))
        assert len(data["cases"]) >= 7

    # G006: Missing opening balance on average-balance ROE/ROA -> N/A (never substitute closing!)
    cur = _bundle(
        "2025-12-31",
        {
            "revenue": "1000",
            "cogs": "600",
            "gross_profit": "400",
            "ebit": "200",
            "net_income": "120",
            "cash": "150",
            "receivables": "250",
            "inventory": "100",
            "current_assets": "500",
            "total_assets": "1200",
            "current_liabilities": "250",
            "noncurrent_debt": "300",
            "total_liabilities": "550",
            "equity": "650",
            "cfo": "150",
        },
    )
    res_no_prior = {m.metric_id: m for m in compute_all_metrics(cur, None)}
    assert res_no_prior["FS.ROE"].status == MetricStatus.NA
    assert res_no_prior["FS.ROA"].status == MetricStatus.NA
    assert res_no_prior["FS.ACCRUALS"].status == MetricStatus.NA
    assert res_no_prior["FS.REVENUE_GROWTH"].status == MetricStatus.NA
    assert res_no_prior["FS.GROSS_MARGIN"].value == Decimal("0.4")
    assert res_no_prior["FS.CURRENT_RATIO"].value == Decimal(2)
    assert res_no_prior["FS.QUICK_RATIO"].value == Decimal("1.6")  # (150+250)/250
    assert res_no_prior["FS.NWC"].value == Decimal(250)  # 500-250
    assert res_no_prior["FS.OPERATING_NWC"].value == Decimal(100)  # (250+100)-250
    assert res_no_prior["FS.CASH_CONVERSION"].value == Decimal("1.25")  # 150/120

    # With prior period: average-balance ROE/ROA compute cleanly
    prior = _bundle(
        "2024-12-31",
        {"revenue": "800", "total_assets": "1000", "equity": "550"},
        rev_id="rev-0",
    )
    res_with_prior = {m.metric_id: m for m in compute_all_metrics(cur, prior)}
    assert res_with_prior["FS.ROE"].status == MetricStatus.READY
    assert res_with_prior["FS.ROE"].value == Decimal("0.2")  # 120 / avg(550, 650) = 120/600 = 0.2
    assert res_with_prior["FS.ROE"].substituted_expression() == "(120) / (((550) + (650)) / 2)"
    assert "Exact authoritative result: 0.2" in res_with_prior["FS.ROE"].explanation()
    assert res_with_prior["FS.REVENUE_GROWTH"].value == Decimal("0.25")  # (1000-800)/800


def test_zero_denominator_is_na_and_negative_denominator_is_qualified() -> None:
    b_zero = _bundle(
        "2025-12-31",
        {"revenue": "0", "gross_profit": "0", "current_assets": "100", "current_liabilities": "0"},
    )
    r_zero = {m.metric_id: m for m in compute_all_metrics(b_zero, None)}
    assert r_zero["FS.GROSS_MARGIN"].status == MetricStatus.NA
    assert r_zero["FS.CURRENT_RATIO"].status == MetricStatus.NA

    # Negative equity -> Qualified with numeric value & explanation
    b_neg = _bundle(
        "2025-12-31",
        {
            "net_income": "-50",
            "cfo": "20",
            "noncurrent_debt": "200",
            "total_liabilities": "400",
            "equity": "-100",
        },
    )
    p_neg = _bundle("2024-12-31", {"equity": "-100"}, rev_id="rev-0")
    r_neg = {m.metric_id: m for m in compute_all_metrics(b_neg, p_neg)}
    assert r_neg["FS.ROE"].status == MetricStatus.QUALIFIED
    assert r_neg["FS.ROE"].value == Decimal("0.5")
    assert r_neg["FS.DEBT_TO_EQUITY"].status == MetricStatus.QUALIFIED
    assert r_neg["FS.CASH_CONVERSION"].status == MetricStatus.QUALIFIED


def test_mixed_currency_or_scope_blocks_comparative_metrics() -> None:
    cur = _bundle(
        "2025-12-31", {"revenue": "1000", "net_income": "100", "equity": "500"}, currency="USD"
    )
    prior = _bundle(
        "2024-12-31", {"revenue": "900", "equity": "450"}, currency="SYP", rev_id="rev-0"
    )
    res = {m.metric_id: m for m in compute_all_metrics(cur, prior)}
    assert res["FS.REVENUE_GROWTH"].status == MetricStatus.BLOCKED
    assert res["FS.ROE"].status == MetricStatus.BLOCKED


def test_explicit_zero_distinct_from_missing_and_bridges() -> None:
    prior = _bundle(
        "2024-12-31",
        {
            "cash": "50",
            "receivables": "100",
            "inventory": "80",
            "current_assets": "230",
            "current_liabilities": "90",
        },
        rev_id="rev-0",
    )
    cur = _bundle(
        "2025-12-31",
        {
            "cash": "0",
            "receivables": None,
            "inventory": "100",
            "current_assets": "250",
            "current_liabilities": "100",
            "net_income": "80",
            "cfo": "110",
        },
    )
    res = {m.metric_id: m for m in compute_all_metrics(cur, prior)}
    # Receivables is Missing -> Quick Ratio is N/A, never silently treats Missing as 0
    assert res["FS.QUICK_RATIO"].status == MetricStatus.NA
    wc = compute_working_capital_bridge(cur, prior)
    assert len(wc) == 6
    assert wc[2].value is None  # Δ Receivables missing -> None
    p2c = compute_profit_to_cash_bridge(cur, prior)
    assert p2c[0].value == Decimal(80)
    assert p2c[-1].value == Decimal(110)
