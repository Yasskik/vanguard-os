from dataclasses import replace
from decimal import Decimal as D

import pytest

from vanguard.domain.engine.portfolio import (
    Event,
    FlowBoundary,
    Instrument,
    Portfolio,
    exact_twr,
    replay,
)
from vanguard.domain.engine.results import MetricStatus

P = Portfolio("p", "Synthetic", "demo", "acct", "XTS", "r")
I = Instrument("p", "s", "equity", "XTS", "r")
ASOF = "2025-12-31"


def ev(id, seq, kind, **kwargs):
    return Event(id, "p", "2025-12-31", seq, kind, "XTS", "r", source="Synthetic fixture", **kwargs)


def golden_events():
    return [
        ev("open", 1, "opening_cash", amount_text="2000"),
        ev("buy1", 2, "buy", security_id="s", quantity_text="10", price_text="100", fee_text="10"),
        ev("buy2", 3, "buy", security_id="s", quantity_text="5", price_text="120", fee_text="5"),
        ev("sale", 4, "sell", security_id="s", quantity_text="6", price_text="130", fee_text="6"),
    ]


def test_g024_weighted_average_partial_disposal_and_exact_trace():
    l = replay(P, [I], golden_events(), as_of=ASOF)
    assert l.cash[P.base] == 1159
    h = l.holdings["s"]
    assert h.quantity == 9 and h.basis == 969
    assert l.realized[P.base] == 128
    trace = l.traces[-1]
    assert trace.metric == "PF.REALIZED" and trace.value == D(128)
    assert trace.operands[-2].value == 646 and trace.operands[-1].value == 774
    assert "6 × 130" in trace.substitution and "buy1" in trace.input_ids
    assert trace.trace_id == replay(P, [I], golden_events(), as_of=ASOF).traces[-1].trace_id


def test_split_dividend_fees_withdrawal_and_full_disposal():
    rows = golden_events() + [
        ev("split", 5, "split", security_id="s", quantity_text="2", price_text="1"),
        ev("div", 6, "dividend", security_id="s", amount_text="15"),
        ev("tax", 7, "tax", amount_text="3"),
        ev("out", 8, "transfer_out", amount_text="100"),
    ]
    l = replay(P, [I], rows, as_of=ASOF)
    assert l.holdings["s"].quantity == 18 and l.holdings["s"].basis == 969
    assert l.cash[P.base] == 1071 and l.income[P.base] == 15 and l.expenses[P.base] == 3
    assert [f.amount for f in l.flows] == [D(2000), D(-100)]
    closed = replay(
        P,
        [I],
        rows + [ev("final", 9, "sell", security_id="s", quantity_text="18", price_text="60")],
        as_of=ASOF,
    )
    assert closed.holdings["s"].quantity == closed.holdings["s"].basis == 0


def test_review_idempotency_reversal_and_no_overdraft():
    rows = golden_events()
    assert replay(P, [I], rows + [rows[0]], as_of=ASOF).cash[P.base] == 1159
    with pytest.raises(ValueError, match="Conflicting"):
        replay(P, [I], rows + [replace(rows[0], amount_text="100")], as_of=ASOF)
    with pytest.raises(ValueError, match="negative"):
        replay(P, [I], rows + [ev("overdraw", 5, "withdrawal", amount_text="9999")], as_of=ASOF)
    with pytest.raises(ValueError, match="short"):
        replay(
            P,
            [I],
            rows + [ev("short", 5, "sell", security_id="s", quantity_text="50", price_text="1")],
            as_of=ASOF,
        )
    with pytest.raises(ValueError, match="Unsupported"):
        replay(P, [I], rows + [ev("bad", 5, "CFD")], as_of=ASOF)
    review = replace(ev("review", 5, "CFD", note="Unsupported leverage"), state="Unsupported")
    assert replay(P, [I], rows + [review], as_of=ASOF).issues
    reverse = Event(
        "rev",
        "p",
        "2026-01-01",
        1,
        "reverse",
        source="Corrected statement",
        note="Reverse sale",
        reversal_of="sale",
    )
    assert replay(P, [I], rows + [reverse], as_of=ASOF).holdings["s"].quantity == 9
    later = replay(P, [I], rows + [reverse], as_of="2026-01-01")
    assert (
        later.holdings["s"].quantity == 15
        and later.cash[P.base] == 385
        and "sale" in later.reversed_ids
    )
    with pytest.raises(ValueError):
        replay(P, [I], rows + [replace(reverse, reversal_of="buy1")], as_of="2026-01-01")


def test_actual_fx_and_no_cash_flow_for_internal_events():
    rows = [
        ev("open", 1, "opening_cash", amount_text="2000"),
        ev(
            "fx",
            2,
            "fx",
            amount_text="100",
            target_currency="TEST_B",
            target_regime="r2",
            target_amount_text="200",
            fee_text="2",
        ),
    ]
    l = replay(P, [], rows, as_of=ASOF)
    assert l.cash[P.base] == 1898 and l.cash[("TEST_B", "r2")] == 200
    assert len(l.flows) == 1 and l.traces[0].value == 2


def test_g027_g028_twr_with_missing_and_withdrawal():
    deposit = FlowBoundary(
        "dep",
        "2025-12-30",
        1,
        D(50),
        D(110),
        D(160),
        ("source",),
        "Verified synthetic pre/post NAV",
    )
    t = exact_twr(D(100), D(176), [deposit], as_of=ASOF)
    assert t.value == D("0.21") and t.status == MetricStatus.READY
    cash = replace(deposit, flow=D(100), before=D(100), after=D(200))
    assert exact_twr(D(100), D(200), [cash], as_of=ASOF).value == 0
    withdrawal = replace(deposit, flow=D(-20), before=D(100), after=D(80))
    assert exact_twr(D(100), D(88), [withdrawal], as_of=ASOF).value == D(".1")
    assert exact_twr(D(100), D(176), [replace(deposit, before=None)], as_of=ASOF).value is None
    assert exact_twr(D(0), D(100), [], as_of=ASOF).value is None
    assert exact_twr(D(100), D(176), [replace(deposit, after=D(161))], as_of=ASOF).value is None
    assert exact_twr(D(100), D(105), [], as_of=ASOF).value == D(".05")  # dividend/internal gains


def test_cross_portfolio_and_duplicate_sequence_refusal():
    rows = golden_events()
    with pytest.raises(ValueError, match="Cross-portfolio"):
        replay(
            P,
            [I],
            rows + [replace(rows[-1], id="different", portfolio_id="other", sequence=5)],
            as_of=ASOF,
        )
    with pytest.raises(ValueError, match="Duplicate chronological"):
        replay(P, [I], rows + [replace(rows[-1], id="different")], as_of=ASOF)
