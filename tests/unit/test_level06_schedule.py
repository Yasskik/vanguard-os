"""Level 06 unit tests: schedule G022/G023, DSCR G020/G021, demo numbers."""

from __future__ import annotations

from decimal import Decimal

from vanguard.domain.engine.credit_dscr import (
    Adjustment,
    CfadsInputs,
    CovenantDef,
    compute_cfads,
    compute_dscr,
    demo_2026_cfads_and_dscr,
    evaluate_covenant,
    g020_dscr,
    g021_dscr,
)
from vanguard.domain.engine.credit_schedule import (
    FacilityTerms,
    build_schedule,
    demo_hypothetical_facility,
    fixture_annuity_two_period,
    fixture_balloon,
    fixture_g022,
    fixture_g023,
    fixture_irregular_final,
    fixture_monthly_annuity_rounded,
)
from vanguard.domain.engine.results import MetricStatus

TOL = Decimal("0.000001")


def test_g022_zero_rate() -> None:
    r = fixture_g022()
    assert r.status is MetricStatus.READY
    assert all(ln.debt_service == Decimal(250) for ln in r.lines)
    assert r.final_balance_ok()


def test_g023_equal_principal_interest() -> None:
    r = fixture_g023()
    assert r.status is MetricStatus.READY
    assert [ln.debt_service for ln in r.lines] == [Decimal(600), Decimal(550)]
    assert r.final_balance_ok()


def test_annuity_two_period() -> None:
    r = fixture_annuity_two_period()
    assert r.status is MetricStatus.READY
    assert abs(r.lines[0].interest - Decimal(100)) < TOL
    assert abs(r.lines[0].debt_service - Decimal("576.1904761904761904761904762")) < TOL
    assert r.final_balance_ok()


def test_balloon() -> None:
    r = fixture_balloon()
    assert [ln.debt_service for ln in r.lines] == [
        Decimal(300),
        Decimal(280),
        Decimal(260),
        Decimal(440),
    ]
    assert r.final_balance_ok()


def test_monthly_annuity_contract_rounding() -> None:
    r = fixture_monthly_annuity_rounded()
    assert r.lines[0].debt_service == Decimal("106.62")
    assert r.lines[-1].debt_service == Decimal("106.60")
    assert r.lines[-1].closing == Decimal(0)


def test_irregular_final_rounding() -> None:
    r = fixture_irregular_final()
    assert [ln.debt_service for ln in r.lines] == [
        Decimal("333.33"),
        Decimal("333.33"),
        Decimal("333.34"),
    ]
    assert r.final_balance_ok()


def test_missing_rate_na_zero_rate_ok() -> None:
    missing = build_schedule(
        FacilityTerms(
            principal=Decimal(100),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=2,
            frequency="annual",
            rate_type="fixed",
            annual_rate=None,
            amortization_type="equal_principal",
        )
    )
    assert missing.status is MetricStatus.NA
    zero = build_schedule(
        FacilityTerms(
            principal=Decimal(100),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=2,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal(0),
            amortization_type="equal_principal",
        )
    )
    assert zero.status is MetricStatus.READY


def test_g020_dscr() -> None:
    r = g020_dscr()
    assert r.status is MetricStatus.READY
    assert r.unadjusted_dscr is not None
    assert abs(r.unadjusted_dscr - Decimal("1.2")) < TOL


def test_g021_period_mismatch_blocked() -> None:
    r = g021_dscr()
    assert r.status is MetricStatus.BLOCKED


def test_zero_debt_service_na() -> None:
    cf = compute_cfads(CfadsInputs(Decimal(100), Decimal(20), Decimal(10), "XTS", "2025"))
    r = compute_dscr(cf, Decimal(0))
    assert r.status is MetricStatus.NA


def test_demo_2026_numbers() -> None:
    cf, ds = demo_2026_cfads_and_dscr()
    assert abs(cf.unadjusted - Decimal("30.61904761904761904761904761")) < TOL
    assert abs(ds.unadjusted_dscr - Decimal("1.458049886621315192743764171")) < TOL
    adj = Adjustment(
        Decimal(5),
        "owner illustrative add-back",
        "plan demo",
        "educational",
        "one-off",
        period_label="2026",
    )
    _cf2, ds2 = demo_2026_cfads_and_dscr(adjustment=adj)
    assert abs(ds2.adjusted_dscr - Decimal("1.696145124716553287981859410")) < TOL
    assert abs(ds2.unadjusted_dscr - ds.unadjusted_dscr) < TOL


def test_demo_facility_debt_service() -> None:
    r = build_schedule(demo_hypothetical_facility())
    assert [ln.debt_service for ln in r.lines] == [
        Decimal(21),
        Decimal("19.5"),
        Decimal(18),
        Decimal("16.5"),
    ]


def test_incomplete_adjustment_skipped() -> None:
    cf = compute_cfads(
        CfadsInputs(Decimal(100), Decimal(20), Decimal(10), "XTS", "2025"),
        [Adjustment(Decimal(5), "x", "", "", "one-off")],
    )
    assert cf.unadjusted == Decimal(110)
    assert cf.adjusted == Decimal(110)
    assert len(cf.incomplete_adjustments) == 1


def test_currency_mismatch_blocked() -> None:
    cf = compute_cfads(CfadsInputs(Decimal(100), Decimal(20), Decimal(10), "XTS", "2025"))
    r = compute_dscr(cf, Decimal(50), debt_service_currency="USD")
    assert r.status is MetricStatus.BLOCKED


def test_covenant_requires_source() -> None:
    flag = evaluate_covenant(
        CovenantDef("Min DSCR", "DSCR", ">=", Decimal("1.25"), "", ""),
        Decimal("1.5"),
    )
    assert flag.status == "Not tested"
    flag2 = evaluate_covenant(
        CovenantDef("Min DSCR", "DSCR", ">=", Decimal("1.25"), "agreement", "2025-12-31"),
        Decimal("1.5"),
    )
    assert flag2.status == "Met"
