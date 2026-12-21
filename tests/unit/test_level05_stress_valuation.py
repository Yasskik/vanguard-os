"""Level 05 unit tests: stress hand-calc, DDM G018, RI G019, multi-year DDM."""

from __future__ import annotations

from decimal import Decimal

from vanguard.application.bank_valuation import run_multiyear_ddm_example
from vanguard.domain.engine.bank_stress import (
    StressBaseFacts,
    demo_stress_assumptions,
    run_bank_stress,
)
from vanguard.domain.engine.bank_valuation import (
    CostOfEquity,
    RiPeriodInput,
    compute_ddm_constant,
    compute_pe,
    compute_residual_income,
    corporate_fcff_eligible_for_bank,
    run_bank_valuation,
)
from vanguard.domain.engine.results import MetricStatus

TOL = Decimal("0.000001")


def _base() -> StressBaseFacts:
    return StressBaseFacts(
        net_interest_income=Decimal(50),
        customer_deposits=Decimal(700),
        gross_loans=Decimal(800),
        eligible_capital=Decimal(150),
        rwa=Decimal(1000),
        currency="XTS",
        period_end="2025-12-31",
        source_note="synthetic educational",
    )


def test_stress_base_hand_calc() -> None:
    r = run_bank_stress("Base", _base(), demo_stress_assumptions("Base"))
    assert r.net_interest_income == Decimal(50)
    assert r.pre_tax_profit == Decimal(25)
    assert r.tax == Decimal(5)
    assert r.net_income == Decimal(20)
    assert r.dividends == Decimal(8)
    assert r.closing_equity == Decimal(162)
    assert r.equity_bridge_ok()
    assert r.car_forecast_status == "Unsupported"
    assert r.deposits_closing == Decimal(700)
    assert r.roe_avg_equity is not None
    # 20 / ((150+162)/2) = 20/156 ≈ 0.128205 → ~12.82%
    assert abs(r.roe_avg_equity - Decimal(20) / Decimal(156)) < TOL


def test_stress_adverse_hand_calc() -> None:
    r = run_bank_stress("Adverse", _base(), demo_stress_assumptions("Adverse"))
    assert r.net_interest_income == Decimal(48)
    assert r.impairment_charge == Decimal(26)
    assert r.pre_tax_profit == Decimal(7)
    assert r.tax == Decimal("1.4")
    assert r.net_income == Decimal("5.6")
    assert r.dividends == Decimal("2.24")
    assert r.closing_equity == Decimal("153.36")
    assert r.deposits_closing == Decimal(630)
    assert r.equity_bridge_ok()
    # Impairment affects equity only via NI (once)
    assert r.car_forecast_status == "Unsupported"


def test_stress_favorable_hand_calc() -> None:
    r = run_bank_stress("Favorable", _base(), demo_stress_assumptions("Favorable"))
    assert r.net_interest_income == Decimal(51)
    assert r.impairment_charge == Decimal(8)
    assert r.pre_tax_profit == Decimal(28)
    assert r.tax == Decimal("5.6")
    assert r.net_income == Decimal("22.4")
    assert r.dividends == Decimal("8.96")
    assert r.closing_equity == Decimal("163.44")
    assert r.equity_bridge_ok()


def test_g018_ddm_constant() -> None:
    r = compute_ddm_constant(Decimal(5), Decimal("0.10"), Decimal("0.04"))
    assert r.status is MetricStatus.READY
    assert r.value_per_share is not None
    assert abs(r.value_per_share - Decimal("83.333333333333")) < TOL


def test_ddm_ke_le_g_blocked() -> None:
    r = compute_ddm_constant(Decimal(5), Decimal("0.04"), Decimal("0.04"))
    assert r.status is MetricStatus.BLOCKED


def test_g019_residual_income() -> None:
    r = compute_residual_income(
        Decimal(100),
        (
            RiPeriodInput("1", Decimal(15), Decimal(5)),
            RiPeriodInput("2", Decimal("16.5"), Decimal("6.5")),
        ),
        Decimal("0.10"),
        terminal_ri=Decimal(0),
        terminal_assumption="terminal RI = 0",
    )
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal("109.090909090909")) < TOL
    # Roll-forward: 100+15-5=110; 110+16.5-6.5=120
    assert r.periods[0][3] == Decimal(110)
    assert r.periods[1][3] == Decimal(120)


def test_multiyear_ddm_plan_example() -> None:
    b = run_multiyear_ddm_example()
    assert b.ddm is not None
    assert b.ddm.value_per_share is not None
    assert abs(b.ddm.value_per_share - Decimal("64.492985")) < Decimal("0.000001")


def test_fcff_blocked_for_banks() -> None:
    ok, reason, status = corporate_fcff_eligible_for_bank()
    assert not ok
    assert status is MetricStatus.BLOCKED
    assert "not eligible for banks" in reason.casefold() or "mandate" in reason.casefold()
    ok2, reason2, status2 = corporate_fcff_eligible_for_bank(override_reason="teaching only")
    assert ok2
    assert status2 is MetricStatus.QUALIFIED
    assert "Educational" in reason2


def test_pe_negative_earnings_na() -> None:
    r = compute_pe(Decimal(10), Decimal(-1), aligned=True)
    assert r.status is MetricStatus.NA


def test_pe_noncomparable_blocked() -> None:
    r = compute_pe(Decimal(10), Decimal(2), aligned=False, alignment_note="period mismatch")
    assert r.status is MetricStatus.BLOCKED


def test_ke_labelled_not_wacc() -> None:
    b = run_bank_valuation(
        method="DDM",
        ke=CostOfEquity(Decimal("0.10"), "demo", "XTS", "nominal", "2025-12-31"),
        currency="XTS",
        dps1=Decimal(5),
        g=Decimal("0.04"),
    )
    assert b.ke_label == "cost of equity (Ke)"
    assert "WACC" not in b.ke_label
