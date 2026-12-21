"""Level 04 unit tests: forecast fixture, FCFF/DCF goldens G008–G012, edge cases."""

from __future__ import annotations

from decimal import Decimal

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
    run_forecast,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.valuation import (
    BridgeItem,
    PriceRef,
    ShareCount,
    WaccInput,
    build_sensitivity_heatmap,
    compute_dcf_ev,
    compute_fcff,
    compute_gordon_terminal,
    run_valuation,
)

TOL = Decimal("0.000001")


def _base(**kwargs: object) -> BaseYearFacts:
    defaults: dict[str, object] = {
        "year": "2025",
        "currency": "XTS",
        "revenue": Decimal(500),
        "cogs": Decimal(300),
        "opex": Decimal(110),
        "ebit": Decimal(90),
        "interest": Decimal(20),
        "tax": Decimal(20),
        "net_income": Decimal(50),
        "cash": Decimal(100),
        "receivables": Decimal(90),
        "inventory": Decimal(60),
        "current_assets": Decimal(250),
        "noncurrent_assets": Decimal(340),
        "total_assets": Decimal(590),
        "current_liabilities": Decimal(110),
        "noncurrent_debt": Decimal(230),
        "total_liabilities": Decimal(340),
        "equity": Decimal(250),
        "cfo": Decimal(70),
        "cfi": Decimal(-80),
        "cff": Decimal(0),
        "depreciation": Decimal(40),
        "reconciled": True,
        "revision_ids": ("rev-demo",),
    }
    defaults.update(kwargs)
    return BaseYearFacts(**defaults)  # type: ignore[arg-type]


def _hand_calc_assumptions() -> list[Assumption]:
    return [
        Assumption(KEY_GROWTH, Decimal("0.10"), "fraction", "scenario", "10%", "t"),
        Assumption(KEY_COGS_RATIO, Decimal("0.60"), "fraction", "manual", "60%", "t"),
        Assumption(KEY_OPEX_RATIO, Decimal("0.22"), "fraction", "manual", "22%", "t"),
        Assumption(KEY_INTEREST_RATE, Decimal("0.10"), "fraction", "manual", "10%", "t"),
        Assumption(KEY_TAX_RATE, Decimal(20) / Decimal(70), "fraction", "manual", "20/70", "t"),
        Assumption(
            KEY_DSO_DAYS,
            (Decimal(90) / Decimal(500)) * Decimal(365),
            "days",
            "hist",
            "dso",
            "t",
        ),
        Assumption(
            KEY_DIO_DAYS,
            (Decimal(60) / Decimal(300)) * Decimal(365),
            "days",
            "hist",
            "dio",
            "t",
        ),
        Assumption(
            KEY_DPO_DAYS,
            (Decimal(110) / Decimal(300)) * Decimal(365),
            "days",
            "hist",
            "dpo",
            "t",
        ),
        Assumption(KEY_DEP_RATE, Decimal(40) / Decimal(300), "fraction", "manual", "40/300", "t"),
        Assumption(KEY_CAPEX_RATIO, Decimal("0.16"), "fraction", "manual", "16%", "t"),
        Assumption(KEY_DIVIDEND_AMOUNT, Decimal(0), "currency", "manual", "explicit 0", "t"),
    ]


def test_hand_calc_2026_cash_and_fcff() -> None:
    res = run_forecast(_base(), _hand_calc_assumptions(), horizon=1)
    assert res.status is MetricStatus.READY
    y = res.years[0]
    assert y.year == "2026"
    assert abs(y.revenue - Decimal(550)) <= TOL
    assert abs(y.ebit - Decimal(99)) <= TOL
    assert abs(y.interest - Decimal(23)) <= TOL
    assert abs(y.tax - Decimal("21.714286")) <= Decimal("0.000001")
    assert abs(y.net_income - Decimal("54.285714")) <= Decimal("0.000001")
    assert abs(y.receivables - Decimal(99)) <= TOL
    assert abs(y.inventory - Decimal(66)) <= TOL
    assert abs(y.payables - Decimal(121)) <= TOL
    assert abs(y.depreciation - Decimal("45.333333")) <= Decimal("0.000001")
    assert abs(y.capex - Decimal(88)) <= TOL
    assert abs(y.net_fixed_assets - Decimal("382.666667")) <= Decimal("0.000001")
    assert abs(y.cash - Decimal("107.619048")) <= Decimal("0.000001")
    assert abs(y.fcff - Decimal("24.047619")) <= Decimal("0.000001")
    assert y.balance_ok
    assert abs(y.total_assets - (y.total_liabilities + y.equity)) <= TOL  # type: ignore[operator]


def test_g008_fcff() -> None:
    r = compute_fcff(Decimal(100), Decimal("0.25"), Decimal(12), Decimal(20), Decimal(7))
    assert r.status is MetricStatus.READY
    assert abs(r.value - Decimal(60)) <= TOL  # type: ignore[operator]


def test_g009_gordon_terminal() -> None:
    r = compute_gordon_terminal(Decimal(100), Decimal("0.10"), Decimal("0.03"))
    assert r.status is MetricStatus.READY
    assert abs(r.value - Decimal("1471.428571428571")) <= TOL  # type: ignore[operator]


def test_g010_wacc_equals_g_blocked() -> None:
    r = compute_gordon_terminal(Decimal(100), Decimal("0.03"), Decimal("0.03"))
    assert r.status is MetricStatus.BLOCKED
    assert r.value is None


def test_g011_dcf_ev() -> None:
    st, ev, _pvt, _pvs, _msg = compute_dcf_ev(
        [Decimal(60), Decimal(66), Decimal("72.6")],
        Decimal("0.10"),
        Decimal("0.03"),
    )
    assert st is MetricStatus.READY
    assert ev is not None
    assert abs(ev - Decimal("966.23376623376623376623376623376627")) <= TOL


def test_g012_equity_bridge() -> None:
    # Build minimal forecast then override via run_valuation bridge math path
    from vanguard.domain.engine.valuation import _bridge_equity

    st, eq, vps, _w = _bridge_equity(
        Decimal(1000),
        [
            BridgeItem("excess_cash", "Excess cash", Decimal(100), "t", "2026-01-01"),
            BridgeItem("debt", "Debt", Decimal(300), "t", "2026-01-01"),
            BridgeItem("other_claims", "Other", Decimal(50), "t", "2026-01-01"),
        ],
        ShareCount(Decimal(10), "2026-01-01", "t"),
    )
    assert st is MetricStatus.READY
    assert eq == Decimal(750)
    assert vps == Decimal(75)


def test_unreconciled_history_not_ready() -> None:
    res = run_forecast(_base(reconciled=False), _hand_calc_assumptions(), horizon=1)
    assert res.status is MetricStatus.BLOCKED


def test_negative_cash_qualified_no_auto_finance() -> None:
    # Huge capex to force cash negative
    assumps = _hand_calc_assumptions()
    assumps = [a for a in assumps if a.key != KEY_CAPEX_RATIO] + [
        Assumption(KEY_CAPEX_RATIO, Decimal("0.80"), "fraction", "manual", "stress", "t")
    ]
    res = run_forecast(_base(), assumps, horizon=1)
    y = res.years[0]
    assert y.cash is not None and y.cash < 0
    assert y.cash_shortfall
    assert y.status is MetricStatus.QUALIFIED
    assert res.status is MetricStatus.QUALIFIED
    assert any("shortfall" in w.lower() or "automatic" in w.lower() for w in y.warnings)


def test_tax_zero_when_ebt_nonpositive() -> None:
    # High interest to push EBT negative
    assumps = _hand_calc_assumptions()
    assumps = [a for a in assumps if a.key != KEY_INTEREST_RATE] + [
        Assumption(KEY_INTEREST_RATE, Decimal("2.0"), "fraction", "manual", "stress", "t")
    ]
    res = run_forecast(_base(), assumps, horizon=1)
    y = res.years[0]
    assert y.ebt is not None and y.ebt <= 0
    assert y.tax == Decimal(0)


def test_missing_assumption_blocked_not_zero() -> None:
    assumps = [a for a in _hand_calc_assumptions() if a.key != KEY_GROWTH]
    res = run_forecast(_base(), assumps, horizon=1)
    assert res.years[0].status is MetricStatus.BLOCKED
    assert res.years[0].revenue is None
    assert KEY_GROWTH in res.years[0].missing_keys


def test_explicit_financing_event() -> None:
    events = [FinancingEvent("2026", "draw", Decimal(50), Decimal("0.10"), "Bridge loan")]
    res = run_forecast(_base(), _hand_calc_assumptions(), events, horizon=1)
    y = res.years[0]
    assert y.debt == Decimal(280)  # 230 + 50
    assert y.cff == Decimal(50)  # draw, no dividends


def test_double_count_cash_blocked() -> None:
    fc = run_forecast(_base(), _hand_calc_assumptions(), horizon=2)
    dcf = run_valuation(
        fc,
        wacc=WaccInput(Decimal("0.10"), "owner", "XTS", "nominal", "2026-12-21"),
        growth=Decimal("0.03"),
        bridge_items=[
            BridgeItem("excess_cash", "A", Decimal(10), "t", "2026-01-01", source_fact_id="f1"),
            BridgeItem(
                "other_nonop_assets", "B", Decimal(5), "t", "2026-01-01", source_fact_id="f1"
            ),
        ],
        shares=ShareCount(Decimal(10), "2026-01-01", "t"),
    )
    assert dcf.status is MetricStatus.BLOCKED
    assert any("Double-count" in w for w in dcf.warnings)


def test_missing_shares_blocked() -> None:
    fc = run_forecast(_base(), _hand_calc_assumptions(), horizon=2)
    dcf = run_valuation(
        fc,
        wacc=WaccInput(Decimal("0.10"), "owner", "XTS", "nominal", "2026-12-21"),
        growth=Decimal("0.03"),
        bridge_items=[BridgeItem("debt", "Debt", Decimal(0), "t", "2026-01-01")],
        shares=ShareCount(None, "", ""),
    )
    assert dcf.status is MetricStatus.BLOCKED


def test_stale_price_qualified() -> None:
    fc = run_forecast(_base(), _hand_calc_assumptions(), horizon=2)
    dcf = run_valuation(
        fc,
        wacc=WaccInput(Decimal("0.10"), "owner", "XTS", "nominal", "2026-12-21"),
        growth=Decimal("0.03"),
        bridge_items=[BridgeItem("debt", "Debt", Decimal(0), "t", "2026-01-01")],
        shares=ShareCount(Decimal(10), "2026-12-21", "t"),
        price=PriceRef(Decimal(50), "2025-01-01", "XTS", "old"),
        valuation_date=__import__("datetime").date(2026, 12, 21),
    )
    assert dcf.price_status is MetricStatus.QUALIFIED


def test_heatmap_invalid_cells_na() -> None:
    fc = run_forecast(_base(), _hand_calc_assumptions(), horizon=2)
    hm = build_sensitivity_heatmap(
        fc,
        base_wacc=Decimal("0.10"),
        base_g=Decimal("0.03"),
        bridge_items=[BridgeItem("debt", "Debt", Decimal(0), "t", "2026-01-01")],
        shares=ShareCount(Decimal(10), "2026-01-01", "t"),
    )
    assert len(hm.cells) == 25
    na_cells = [c for c in hm.cells if c.status is MetricStatus.NA]
    assert na_cells, "expected at least one WACC<=g cell as N/A"
    for c in na_cells:
        assert c.value is None


def test_wacc_currency_mismatch_blocked() -> None:
    fc = run_forecast(_base(), _hand_calc_assumptions(), horizon=2)
    dcf = run_valuation(
        fc,
        wacc=WaccInput(Decimal("0.10"), "owner", "USD", "nominal", "2026-12-21"),
        growth=Decimal("0.03"),
        bridge_items=[BridgeItem("debt", "Debt", Decimal(0), "t", "2026-01-01")],
        shares=ShareCount(Decimal(10), "2026-01-01", "t"),
    )
    assert dcf.status is MetricStatus.BLOCKED
