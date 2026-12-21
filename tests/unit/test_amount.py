"""Unit tests for Amount / Decimal TEXT policy."""

from __future__ import annotations

from decimal import Decimal

import pytest

from vanguard.domain.amount import Amount, AmountError, ValueState, canonical_decimal_text


def test_canonical_round_trip() -> None:
    assert canonical_decimal_text("1471.428571428571") == "1471.428571428571"
    assert canonical_decimal_text(0) == "0"
    assert canonical_decimal_text("-80") == "-80"


def test_float_refused() -> None:
    bad: object = 0.1
    with pytest.raises(AmountError):
        canonical_decimal_text(bad)


@pytest.mark.parametrize("bad", ["1e5", "NaN", "Infinity", "abc", "", "01", "1,000"])
def test_invalid_refused(bad: str) -> None:
    with pytest.raises(AmountError):
        canonical_decimal_text(bad)


def test_missing_not_zero() -> None:
    m = Amount.missing()
    assert m.is_missing
    assert m.value is None
    assert m.display == "Missing"
    z = Amount.entered("0")
    assert z.value == Decimal(0)
    assert z.display == "0"
    assert z.state is ValueState.ENTERED


def test_missing_with_value_rejected() -> None:
    with pytest.raises(AmountError):
        Amount(state=ValueState.MISSING, text="0")
