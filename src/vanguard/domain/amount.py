"""Amount type: Decimal from validated strings only. Missing is not zero."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Self

_DECIMAL_RE = re.compile(r"^-?(0|[1-9]\d*)(\.\d+)?$")


class ValueState(str, Enum):
    MISSING = "Missing"
    NOT_APPLICABLE = "NotApplicable"
    ENTERED = "Entered"
    REVIEW = "Review"
    VERIFIED = "Verified"
    INVALID = "Invalid"
    SUPERSEDED = "Superseded"


class AmountError(ValueError):
    """Invalid amount text or state combination."""


def canonical_decimal_text(raw: object) -> str:
    """Validate a decimal string and return its canonical text. Floats are refused."""
    if isinstance(raw, float):
        raise AmountError("float is not allowed; pass a decimal string")
    if isinstance(raw, int) and not isinstance(raw, bool):
        return format(Decimal(raw), "f")
    if isinstance(raw, Decimal):
        text = format(raw, "f")
    elif isinstance(raw, str):
        text = raw.strip()
    else:
        raise AmountError(f"decimal values must be strings or ints, got {type(raw).__name__}")
    if not _DECIMAL_RE.match(text):
        raise AmountError(f"invalid decimal text: {raw!r}")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise AmountError(f"invalid decimal text: {raw!r}") from exc
    if not value.is_finite():
        raise AmountError(f"non-finite decimal: {raw!r}")
    return format(value, "f")


class Amount:
    """A financial amount with an explicit state. Missing has no value."""

    __slots__ = ("_state", "_text")
    _state: ValueState
    _text: str | None

    def __init__(self, *, state: ValueState, text: str | None = None) -> None:
        if state == ValueState.MISSING:
            if text is not None:
                raise AmountError("Missing must not carry a value")
            self._state = ValueState.MISSING
            self._text = None
            return
        if text is None:
            raise AmountError(f"{state.value} requires a decimal text value")
        self._state = state
        self._text = canonical_decimal_text(text)

    @classmethod
    def missing(cls) -> Self:
        return cls(state=ValueState.MISSING)

    @classmethod
    def entered(cls, text: str) -> Self:
        return cls(state=ValueState.ENTERED, text=text)

    @property
    def state(self) -> ValueState:
        return self._state

    @property
    def is_missing(self) -> bool:
        return self._state is ValueState.MISSING

    @property
    def text(self) -> str | None:
        return self._text

    @property
    def value(self) -> Decimal | None:
        if self._text is None:
            return None
        return Decimal(self._text)

    @property
    def display(self) -> str:
        if self.is_missing or self._text is None:
            return "Missing"
        return self._text

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Amount):
            return NotImplemented
        return self._state is other._state and self._text == other._text

    def __repr__(self) -> str:
        return f"Amount(state={self._state.value!r}, text={self._text!r})"
