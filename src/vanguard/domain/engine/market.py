"""Offline dated observations and strictly comparable research calculations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median

from vanguard.domain.amount import canonical_decimal_text
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace import TraceNode, TraceOperation

VERSION = "1.0.0"
MARKET_KINDS = ("price", "shares", "eps", "bvps", "dps", "volume", "turnover", "split", "rights")
MACRO_KINDS = ("fx", "cpi", "gdp", "inflation", "interest", "benchmark", "commodity", "other")
FREQUENCIES = ("daily", "monthly", "quarterly", "annual", "event")


def iso_day(value: str) -> date:
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError("Use ISO YYYY-MM-DD dates")
    return result


def decimal_value(text: str) -> Decimal:
    if len(text) > 80:
        raise ValueError("Numeric value too long")
    return Decimal(canonical_decimal_text(text))


@dataclass(frozen=True)
class Series:
    id: str
    name: str
    kind: str
    definition: str
    frequency: str
    geography: str
    unit: str
    currency: str = ""
    denomination: str = ""
    security_id: str | None = None
    market: str = ""
    basis: str = ""
    quote_base: str = ""
    quote_counter: str = ""
    purpose: str = ""
    index_base: str = ""
    quote_base_regime: str = ""
    quote_counter_regime: str = ""

    def validate(self) -> None:
        if not all(x.strip() for x in (self.name, self.definition, self.geography, self.unit)):
            raise ValueError("Name, definition, geography and unit required")
        if self.kind not in MARKET_KINDS + MACRO_KINDS or self.frequency not in FREQUENCIES:
            raise ValueError("Unknown observation type or frequency")
        if self.kind in MARKET_KINDS:
            if not self.security_id or not self.market or not self.basis:
                raise ValueError("Security, market/session and basis required")
            if self.kind in ("price", "eps", "bvps", "dps", "turnover"):
                expected = self.currency + ("/share" if self.kind != "turnover" else "")
                if not self.currency or not self.denomination or self.unit != expected:
                    raise ValueError("Explicit currency, denomination and matching unit required")
            if self.kind in ("shares", "volume") and self.unit != "shares":
                raise ValueError("Share quantities must use shares")
            if self.kind in ("eps", "dps") and self.frequency != "annual":
                raise ValueError("Use annual reported per-share amounts (not annualized estimates)")
        elif self.security_id is not None:
            raise ValueError("Macro series cannot be keyed to an issuer security")
        if self.kind == "fx":
            if not all(
                (
                    self.quote_base,
                    self.quote_counter,
                    self.purpose,
                    self.quote_base_regime,
                    self.quote_counter_regime,
                )
            ):
                raise ValueError("FX requires both currencies, their regimes and purpose")
            if (
                self.quote_base == self.quote_counter
                or self.unit != f"{self.quote_counter}/{self.quote_base}"
            ):
                raise ValueError("FX unit must be counter/base; denomination events are separate")
        if self.kind == "cpi" and (not self.index_base or self.unit != "index points"):
            raise ValueError("CPI requires explicit index base and index points")


@dataclass(frozen=True)
class Observation:
    id: str
    series_id: str
    observed: str
    released: str
    value_text: str | None
    scale: int
    source: str
    verified: bool
    revision: int = 1
    supersedes_id: str | None = None
    reason: str = ""

    @property
    def value(self) -> Decimal | None:
        return None if self.value_text is None else decimal_value(self.value_text) * self.scale

    def validate(self, series: Series, as_of: str) -> None:
        if self.series_id != series.id:
            raise ValueError("Observation does not belong to selected series")
        if not self.source.strip() or not (1 <= self.scale <= 10**12):
            raise ValueError("Dated source and positive scale required")
        observed, released, cutoff = map(iso_day, (self.observed, self.released, as_of))
        if observed > released or released > cutoff:
            raise ValueError("Future or inconsistent observation/release date")
        value = self.value
        if value is not None:
            if series.kind in ("price", "shares", "fx", "cpi", "split") and value <= 0:
                raise ValueError("Positive value required")
            if series.kind in ("volume", "turnover", "dps") and value < 0:
                raise ValueError("Negative value not allowed")


@dataclass(frozen=True)
class ResearchValue:
    metric: str
    value: Decimal | None
    unit: str
    status: MetricStatus
    formula: str
    inputs: tuple[str, ...] = ()
    reason: str = ""
    version: str = VERSION
    trace_operands: tuple[TraceNode, ...] = ()
    trace_date: str = ""


def result(
    metric: str,
    unit: str,
    formula: str,
    value: Decimal | None,
    inputs: tuple[str, ...],
    reason: str = "",
    *,
    trace_operands: tuple[TraceNode, ...] = (),
    trace_date: str = "",
) -> ResearchValue:
    return ResearchValue(
        metric,
        value,
        unit,
        MetricStatus.READY if value is not None else MetricStatus.NA,
        formula,
        inputs,
        reason,
        trace_operands=trace_operands,
        trace_date=trace_date,
    )


def observation_node(node_id: str, label: str, obs: Observation, unit: str) -> TraceNode:
    return TraceNode(
        node_id,
        label,
        obs.value,
        unit,
        TraceOperation.OBSERVED,
        source_ids=(obs.id,),
        as_of=obs.observed,
        scale=obs.scale,
        note=f"Released {obs.released} | verified={obs.verified} | {obs.source}",
    )


def usable(obs: Observation | None, as_of: str) -> bool:
    return bool(
        obs
        and obs.verified
        and obs.value is not None
        and iso_day(obs.observed) <= iso_day(obs.released) <= iso_day(as_of)
    )


def age_days(obs: Observation, as_of: str) -> int:
    return (iso_day(as_of) - iso_day(obs.observed)).days


def convert_fx(
    amount: Decimal,
    series: Series,
    obs: Observation,
    *,
    from_currency: str,
    to_currency: str,
    from_regime: str,
    to_regime: str,
    purpose: str,
    as_of: str,
    max_age: int = 7,
) -> ResearchValue:
    def recorded(
        metric: str,
        unit: str,
        formula: str,
        value: Decimal | None,
        ids: tuple[str, ...],
        reason: str = "",
    ) -> ResearchValue:
        return result(
            metric,
            unit,
            formula,
            value,
            ids,
            reason,
            trace_operands=(
                TraceNode("amount", "Amount", amount, from_currency),
                observation_node(
                    "rate", "Selected rate", obs, f"{series.quote_counter}/{series.quote_base}"
                ),
            ),
            trace_date=as_of,
        )

    """Only explicit selection, no fallback rate, no triangulation or regime inference."""
    inputs = (obs.id,)
    if (
        series.kind != "fx"
        or obs.series_id != series.id
        or series.purpose != purpose
        or not usable(obs, as_of)
        or age_days(obs, as_of) > max_age
        or obs.value is None
        or obs.value <= 0
    ):
        return recorded(
            "MACRO.FX",
            to_currency,
            "amount × rate or amount ÷ rate",
            None,
            inputs,
            "Unavailable, stale or incompatible FX observation",
        )
    quote = (
        (series.quote_base, series.quote_base_regime),
        (series.quote_counter, series.quote_counter_regime),
    )
    pair = ((from_currency, from_regime), (to_currency, to_regime))
    if pair == quote:
        return recorded(
            "MACRO.FX", to_currency, f"{amount} × {obs.value}", amount * obs.value, inputs
        )
    if pair == quote[::-1]:
        return recorded(
            "MACRO.FX", to_currency, f"{amount} ÷ {obs.value}", amount / obs.value, inputs
        )
    return recorded(
        "MACRO.FX",
        to_currency,
        "Explicit direction",
        None,
        inputs,
        "Currency or denomination mismatch",
    )


def normalize_index(
    amount: Decimal, series: Series, base: Observation, target: Observation, *, as_of: str
) -> ResearchValue:
    def recorded(
        metric: str,
        unit: str,
        formula: str,
        value: Decimal | None,
        ids: tuple[str, ...],
        reason: str = "",
    ) -> ResearchValue:
        return result(
            metric,
            unit,
            formula,
            value,
            ids,
            reason,
            trace_operands=(
                TraceNode("amount", "Amount", amount, "base units"),
                observation_node("base", "Base index", base, "index"),
                observation_node("target", "Target index", target, "index"),
            ),
            trace_date=as_of,
        )

    ids = (base.id, target.id)
    formula = "amount × target index ÷ base index"
    if (
        series.kind != "cpi"
        or not series.index_base
        or base.series_id != series.id
        or target.series_id != series.id
        or not usable(base, as_of)
        or not usable(target, as_of)
        or base.value is None
        or target.value is None
        or base.value <= 0
        or target.value <= 0
    ):
        return recorded(
            "MACRO.IndexNormalize",
            "index-target units",
            formula,
            None,
            ids,
            "Compatible, released, verified index base and target required",
        )
    return recorded(
        "MACRO.IndexNormalize",
        "index-target units",
        f"{amount} × {target.value} ÷ {base.value}",
        amount * target.value / base.value,
        ids,
        "Analytical normalization only; not accounting restatement",
    )


@dataclass(frozen=True)
class DenominationEvent:
    id: str
    currency: str
    old_regime: str
    new_regime: str
    effective: str
    new_per_old: Decimal
    source: str

    def validate(self) -> None:
        iso_day(self.effective)
        if (
            not self.currency
            or not self.old_regime
            or not self.new_regime
            or self.old_regime == self.new_regime
            or not self.new_per_old.is_finite()
            or self.new_per_old <= 0
            or not self.source
        ):
            raise ValueError("Explicit denomination event, positive factor and source required")

    def convert(
        self, amount: Decimal, from_regime: str, to_regime: str, as_of: str
    ) -> ResearchValue:
        self.validate()
        pair = (from_regime, to_regime)
        valid = iso_day(as_of) >= iso_day(self.effective)
        formula = "amount × new units per old unit"
        value = None
        if valid and pair == (self.old_regime, self.new_regime):
            value = amount * self.new_per_old
            formula = f"{amount} × {self.new_per_old}"
        elif valid and pair == (self.new_regime, self.old_regime):
            value = amount / self.new_per_old
            formula = f"{amount} ÷ {self.new_per_old}"
        return result(
            "MACRO.Denomination",
            f"{self.currency} ({to_regime})",
            formula,
            value,
            (self.id,),
            "" if value is not None else "Incompatible or future regime",
        )


def price_metric(
    kind: str,
    price_series: Series,
    price: Observation,
    input_series: Series,
    operand: Observation,
    *,
    as_of: str,
    max_age: int,
) -> ResearchValue:
    def recorded(
        metric: str,
        unit: str,
        formula: str,
        value: Decimal | None,
        ids: tuple[str, ...],
        reason: str = "",
    ) -> ResearchValue:
        return result(
            metric,
            unit,
            formula,
            value,
            ids,
            reason,
            trace_operands=(
                observation_node("price", "Dated price", price, price_series.currency),
                observation_node(
                    "operand",
                    kind,
                    operand,
                    "shares" if kind == "shares" else input_series.currency,
                ),
            ),
            trace_date=as_of,
        )

    unit = {"shares": price_series.currency, "eps": "x", "bvps": "x", "dps": "fraction"}[kind]
    metric = {
        "shares": "MARKET.CAP",
        "eps": "MARKET.PE",
        "bvps": "MARKET.PB",
        "dps": "MARKET.YIELD",
    }[kind]
    inputs = (price.id, operand.id)
    formula = {
        "shares": "price × dated shares",
        "eps": "price ÷ annual EPS",
        "bvps": "price ÷ book value/share",
        "dps": "annual DPS ÷ price",
    }[kind]
    if (
        price.series_id != price_series.id
        or operand.series_id != input_series.id
        or price_series.kind != "price"
        or input_series.kind != kind
        or price_series.security_id != input_series.security_id
        or not usable(price, as_of)
        or not usable(operand, as_of)
        or age_days(price, as_of) > max_age
        or price.value is None
        or price.value <= 0
        or operand.value is None
        or operand.observed > price.observed
        or operand.released > price.observed
        or input_series.basis != price_series.basis
        or input_series.market != price_series.market
    ):
        return recorded(
            metric, unit, formula, None, inputs, "Missing, stale or incompatible inputs"
        )
    p, v = price.value, operand.value
    if kind == "shares":
        if operand.observed != price.observed or v <= 0:
            return recorded(
                metric, unit, formula, None, inputs, "Share count must match price date"
            )
        return recorded(metric, unit, f"{p} × {v}", p * v, inputs)
    if (price_series.currency, price_series.denomination) != (
        input_series.currency,
        input_series.denomination,
    ):
        return recorded(metric, unit, formula, None, inputs, "Currency or denomination mismatch")
    if age_days(operand, price.observed) > 366 or (kind != "dps" and v <= 0) or v < 0:
        return recorded(
            metric, unit, formula, None, inputs, "Nonpositive denominator or outdated input"
        )
    if kind == "dps":
        return recorded(metric, unit, f"{v} ÷ {p}", v / p, inputs)
    return recorded(metric, unit, f"{p} ÷ {v}", p / v, inputs)


def sample_summary(values: list[Decimal]) -> tuple[int, Decimal | None, list[Decimal]]:
    """Median and midrank percentile (ties share rank, singleton is not ranked)."""
    ordered = sorted(values)
    n = len(ordered)
    if n < 2:
        return n, None, []
    ranks = [
        (Decimal(sum(x < v for x in ordered)) + Decimal(sum(x == v for x in ordered) - 1) / 2)
        / Decimal(n - 1)
        for v in values
    ]
    return n, median(ordered), ranks
