from dataclasses import replace
from decimal import Decimal as D

import pytest

from vanguard.domain.engine.market import (
    DenominationEvent,
    Observation,
    Series,
    convert_fx,
    normalize_index,
    price_metric,
    sample_summary,
)
from vanguard.domain.engine.results import MetricStatus

ASOF = "2026-01-03"
FX = Series(
    "fx",
    "Test FX",
    "fx",
    "Official example",
    "daily",
    "Test",
    "B/A",
    quote_base="A",
    quote_counter="B",
    purpose="research",
    quote_base_regime="A1",
    quote_counter_regime="B1",
)
MARK = Series(
    "p",
    "Test mark",
    "price",
    "Close",
    "daily",
    "Test",
    "XTS/share",
    currency="XTS",
    denomination="r1",
    security_id="s",
    market="M",
    basis="unadjusted",
)


def obs(
    s: Series, value: str, day: str = "2025-12-31", released: str = "2025-12-31"
) -> Observation:
    return Observation(s.id + day, s.id, day, released, value, 1, "Synthetic source", True)


def test_fx_direction_and_regime() -> None:
    FX.validate()
    # Exact kit golden cases G029 and G030, with synthetic currency labels/regimes.
    golden_series = replace(FX, quote_base="TEST_A", quote_counter="TEST_B", unit="TEST_B/TEST_A")
    golden_rate = obs(golden_series, "2")
    forward = convert_fx(
        D(100),
        golden_series,
        golden_rate,
        from_currency="TEST_A",
        to_currency="TEST_B",
        from_regime="A1",
        to_regime="B1",
        purpose="research",
        as_of=ASOF,
    )
    reverse = convert_fx(
        D(100),
        golden_series,
        golden_rate,
        from_currency="TEST_B",
        to_currency="TEST_A",
        from_regime="B1",
        to_regime="A1",
        purpose="research",
        as_of=ASOF,
    )
    assert (forward.value, forward.unit, forward.status) == (D(200), "TEST_B", MetricStatus.READY)
    assert (reverse.value, reverse.unit, reverse.status) == (D(50), "TEST_A", MetricStatus.READY)
    rate = obs(FX, "2")
    kwargs = {
        "from_currency": "A",
        "to_currency": "B",
        "from_regime": "A1",
        "to_regime": "B1",
        "purpose": "research",
        "as_of": ASOF,
    }
    assert convert_fx(D(50), FX, rate, **kwargs).value == D(100)
    assert convert_fx(
        D(100),
        FX,
        rate,
        from_currency="B",
        to_currency="A",
        from_regime="B1",
        to_regime="A1",
        purpose="research",
        as_of=ASOF,
    ).value == D(50)
    for patch in (
        {"purpose": "parallel"},
        {"to_regime": "B2"},
        {"as_of": "2025-12-30"},
        {"as_of": "2026-01-10"},
        {"to_currency": "C"},
    ):
        assert convert_fx(D(50), FX, rate, **(kwargs | patch)).value is None
    assert convert_fx(D(50), FX, replace(rate, verified=False), **kwargs).value is None


def test_cpi_and_denomination() -> None:
    cpi = Series(
        "cpi", "Test CPI", "cpi", "CPI", "annual", "Test", "index points", index_base="2024=100"
    )
    cpi.validate()
    base = obs(cpi, "100", "2024-12-31", "2025-01-01")
    later = obs(cpi, "120", released="2026-01-02")
    val = normalize_index(D(100), cpi, base, later, as_of=ASOF)
    assert (val.value, val.unit, val.status) == (D(120), "index-target units", MetricStatus.READY)
    assert "not accounting restatement" in val.reason
    assert normalize_index(D(100), cpi, base, later, as_of="2026-01-01").value is None
    assert (
        normalize_index(D(100), cpi, base, replace(later, series_id="other"), as_of=ASOF).value
        is None
    )
    ev = DenominationEvent("id", "A", "A1", "A2", "2026-01-01", D(".01"), "Synthetic law")
    assert ev.convert(D(1000), "A1", "A2", ASOF).value == 10
    assert ev.convert(D(10), "A2", "A1", ASOF).value == 1000
    assert ev.convert(D(1000), "A1", "A2", "2025-12-31").value is None
    assert ev.convert(D(1000), "A3", "A2", ASOF).value is None


def test_market_metrics_exact_and_ineligible() -> None:
    price = obs(MARK, "120")
    shares = replace(MARK, id="sh", name="Shares", kind="shares", unit="shares")
    eps = replace(MARK, id="eps", name="EPS", kind="eps", frequency="annual")
    count = obs(shares, "10")
    assert price_metric("shares", MARK, price, shares, count, as_of=ASOF, max_age=7).value == 1200
    assert (
        price_metric(
            "shares",
            MARK,
            price,
            shares,
            replace(count, observed="2025-12-30"),
            as_of=ASOF,
            max_age=7,
        ).value
        is None
    )
    earnings = obs(eps, "12", "2024-12-31", "2025-03-01")
    assert price_metric("eps", MARK, price, eps, earnings, as_of=ASOF, max_age=7).value == 10
    for bad in (replace(earnings, value_text="-1"), replace(earnings, released="2026-01-01")):
        assert (
            price_metric("eps", MARK, price, eps, bad, as_of=ASOF, max_age=7).status
            == MetricStatus.NA
        )
    assert (
        price_metric(
            "eps", MARK, price, replace(eps, denomination="r2"), earnings, as_of=ASOF, max_age=7
        ).value
        is None
    )
    assert (
        price_metric("eps", MARK, price, eps, earnings, as_of="2026-02-01", max_age=7).value is None
    )


def test_validation_and_sample_summary() -> None:
    MARK.validate()
    for bad in (
        obs(MARK, "-1"),
        replace(obs(MARK, "1"), source=""),
        replace(obs(MARK, "1"), scale=0),
        replace(obs(MARK, "1"), released="2026-02-02"),
    ):
        with pytest.raises(ValueError):
            bad.validate(MARK, ASOF)
    assert sample_summary([]) == (0, None, [])
    assert sample_summary([D(1)]) == (1, None, [])
    assert sample_summary([D(3), D(1), D(1)]) == (3, D(1), [D(1), D(".25"), D(".25")])
