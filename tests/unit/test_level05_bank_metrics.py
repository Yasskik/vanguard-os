"""Level 05 unit tests: bank metrics G013–G017 and edge cases."""

from __future__ import annotations

from decimal import Decimal

from vanguard.domain.engine.banking import (
    bank_measures_available,
    compute_car,
    compute_coverage,
    compute_loan_deposit,
    compute_nim,
    compute_npl,
    compute_roa,
    compute_roe,
    islamic_mapping_status,
)
from vanguard.domain.engine.results import MetricStatus

TOL = Decimal("0.000001")


def test_g013_npl() -> None:
    r = compute_npl(Decimal(40), Decimal(800))
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal("0.05")) < TOL


def test_g014_coverage() -> None:
    r = compute_coverage(Decimal(30), Decimal(40))
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal("0.75")) < TOL


def test_g015_nim() -> None:
    r = compute_nim(Decimal(50), Decimal(1000))
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal("0.05")) < TOL


def test_g016_car() -> None:
    r = compute_car(Decimal(150), Decimal(1000))
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal("0.15")) < TOL


def test_g017_car_missing_rwa_no_book_proxy() -> None:
    r = compute_car(None, None, book_equity=Decimal(150))
    assert r.status is MetricStatus.NA
    assert r.value is None
    assert any("Book equity" in w or "Missing RWA" in w for w in r.warnings)


def test_loan_deposit() -> None:
    r = compute_loan_deposit(Decimal(800), Decimal(700))
    assert r.status is MetricStatus.READY
    assert r.value is not None
    assert abs(r.value - Decimal(800) / Decimal(700)) < TOL


def test_npl_net_denominator_blocked() -> None:
    r = compute_npl(Decimal(40), Decimal(760), denominator_kind="net")
    assert r.status is MetricStatus.BLOCKED


def test_roa_roe_missing_average_na() -> None:
    assert compute_roa(Decimal(20), None).status is MetricStatus.NA
    assert compute_roe(Decimal(20), None).status is MetricStatus.NA


def test_roe_negative_equity_na() -> None:
    r = compute_roe(Decimal(10), Decimal(-5))
    assert r.status is MetricStatus.NA


def test_bank_measures_availability() -> None:
    ok, _ = bank_measures_available("bank")
    assert ok
    ok, reason = bank_measures_available("corporate")
    assert not ok
    assert "only available for banks" in reason
    ok, reason = bank_measures_available("insurance")
    assert not ok
    assert "separate profile" in reason.casefold()


def test_islamic_mapping_requires_evidence() -> None:
    acct, status, msg = islamic_mapping_status(
        "تمويل مشاركة", "gross_loans", has_mapping_evidence=False
    )
    assert acct is None
    assert status is MetricStatus.NA
    assert "no mapping evidence" in msg
    acct, status, _ = islamic_mapping_status(
        "تمويل مشاركة", "gross_loans", has_mapping_evidence=True
    )
    assert acct == "gross_loans"
    assert status is MetricStatus.READY
