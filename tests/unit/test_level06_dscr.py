"""Level 06 DSCR-focused unit tests (G020/G021 and demo coverage)."""

from __future__ import annotations

from decimal import Decimal

from vanguard.domain.engine.credit_dscr import (
    Adjustment,
    CfadsInputs,
    compute_cfads,
    compute_dscr,
    demo_2026_cfads_and_dscr,
    g020_dscr,
    g021_dscr,
)
from vanguard.domain.engine.results import MetricStatus

TOL = Decimal("0.000001")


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
