"""Pure Decimal cash-equity ledger, portfolio valuation and reusable calculation traces."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from hashlib import sha256

from vanguard.domain.engine.market import decimal_value, iso_day
from vanguard.domain.engine.results import MetricStatus

VERSION = "1.0.0"
ZERO = Decimal(0)
PRECISION = 50
CurrencyKey = tuple[str, str]
EXTERNAL = {"opening_cash", "deposit", "withdrawal", "transfer_in", "transfer_out"}
SECURITY_EVENTS = {"buy", "sell", "dividend", "split"}
KINDS = (*sorted(EXTERNAL), *sorted(SECURITY_EVENTS), "fee", "tax", "fx", "reverse")
NON_POSTING = {"Review", "Unsupported"}


@dataclass(frozen=True)
class TraceOperand:
    name: str
    value: Decimal | None
    unit: str
    source_ids: tuple[str, ...] = ()
    date: str = ""
    note: str = ""


@dataclass(frozen=True)
class CalculationTrace:
    metric: str
    formula: str
    substitution: str
    value: Decimal | None
    unit: str
    status: MetricStatus
    as_of: str
    operands: tuple[TraceOperand, ...] = ()
    warnings: tuple[str, ...] = ()
    version: str = VERSION

    @property
    def trace_id(self) -> str:
        # Stable for an identical authoritative calculation and lineage.
        return sha256(repr(self).encode("utf-8")).hexdigest()

    @property
    def input_ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(i for op in self.operands for i in op.source_ids if i))

    def text(self) -> str:
        lines = [
            f"{self.metric} · model {self.version} · {self.status.value}",
            f"As of {self.as_of} · trace {self.trace_id}",
            f"Formula: {self.formula}",
            f"Exact substitution: {self.substitution}",
            f"Result: {self.value if self.value is not None else 'N/A'} {self.unit}",
            "Operands:",
        ]
        lines.extend(
            f"{o.name}: {o.value if o.value is not None else 'N/A'} {o.unit} | {o.date} | "
            f"{', '.join(o.source_ids) or 'no source ID'} | {o.note}"
            for o in self.operands
        )
        lines.extend(self.warnings)
        return "\n".join(lines)


@dataclass(frozen=True)
class Portfolio:
    id: str
    name: str
    workspace_kind: str
    account: str
    base_currency: str
    base_regime: str
    method: str = "weighted_average"
    fx_purpose: str = "portfolio"
    max_age: int = 7

    @property
    def base(self) -> CurrencyKey:
        return (self.base_currency, self.base_regime)

    def validate(self) -> None:
        if not all(
            x.strip()
            for x in (
                self.name,
                self.account,
                self.base_currency,
                self.base_regime,
                self.fx_purpose,
            )
        ):
            raise ValueError(
                "Portfolio name, account, base currency/regime and FX purpose required"
            )
        if (
            self.workspace_kind not in ("demo", "real")
            or self.method != "weighted_average"
            or not 0 <= self.max_age <= 365
        ):
            raise ValueError("Invalid portfolio policy")


@dataclass(frozen=True)
class Instrument:
    portfolio_id: str
    security_id: str
    asset_type: str
    currency: str
    regime: str
    price_series_id: str | None = None

    @property
    def key(self) -> CurrencyKey:
        return (self.currency, self.regime)

    def validate(self) -> None:
        if self.asset_type not in ("equity", "etf") or not all(
            (self.security_id, self.currency, self.regime)
        ):
            raise ValueError("Only explicit cash equity or ETF instruments supported")


@dataclass(frozen=True)
class Event:
    id: str
    portfolio_id: str
    effective: str
    sequence: int
    kind: str
    currency: str = ""
    regime: str = ""
    security_id: str | None = None
    quantity_text: str | None = None
    price_text: str | None = None
    amount_text: str | None = None
    fee_text: str = "0"
    target_currency: str = ""
    target_regime: str = ""
    target_amount_text: str | None = None
    source: str = ""
    note: str = ""
    state: str = "Verified"
    reversal_of: str | None = None

    @property
    def key(self) -> CurrencyKey:
        return (self.currency, self.regime)

    @property
    def order(self) -> tuple[str, int, str]:
        return (self.effective, self.sequence, self.id)

    def structural_validate(self) -> None:
        iso_day(self.effective)
        if not self.id or not self.portfolio_id or self.sequence <= 0 or not self.source.strip():
            raise ValueError("Stable ID, chronological sequence and source required")
        if self.state not in ("Verified", *NON_POSTING):
            raise ValueError("Invalid event state")
        for val in (
            self.quantity_text,
            self.price_text,
            self.amount_text,
            self.fee_text,
            self.target_amount_text,
        ):
            if val is not None:
                decimal_value(val)


@dataclass(frozen=True)
class Holding:
    security_id: str
    currency: CurrencyKey
    quantity: Decimal
    basis: Decimal
    event_ids: tuple[str, ...] = ()

    @property
    def average_cost(self) -> Decimal | None:
        if self.quantity <= 0:
            return None
        with localcontext() as ctx:
            ctx.prec = PRECISION
            return self.basis / self.quantity


@dataclass(frozen=True)
class CashFlow:
    event_id: str
    date: str
    sequence: int
    currency: CurrencyKey
    amount: Decimal


@dataclass
class Ledger:
    cash: dict[CurrencyKey, Decimal] = field(default_factory=dict)
    holdings: dict[str, Holding] = field(default_factory=dict)
    realized: dict[CurrencyKey, Decimal] = field(default_factory=dict)
    income: dict[CurrencyKey, Decimal] = field(default_factory=dict)
    expenses: dict[CurrencyKey, Decimal] = field(default_factory=dict)
    flows: list[CashFlow] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    active_ids: list[str] = field(default_factory=list)
    reversed_ids: set[str] = field(default_factory=set)
    traces: list[CalculationTrace] = field(default_factory=list)


def positive(text: str | None, name: str) -> Decimal:
    if text is None:
        raise ValueError(f"{name} required")
    value = decimal_value(text)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _add(target: dict[CurrencyKey, Decimal], key: CurrencyKey, value: Decimal) -> None:
    target[key] = target.get(key, ZERO) + value


def _cash(ledger: Ledger, key: CurrencyKey, change: Decimal) -> None:
    if not all(key):
        raise ValueError("Currency and regime required")
    value = ledger.cash.get(key, ZERO) + change
    if value < 0:
        raise ValueError("Insufficient cash; negative balances forbidden")
    ledger.cash[key] = value


def replay(
    portfolio: Portfolio, instruments: list[Instrument], events: list[Event], *, as_of: str
) -> Ledger:
    """Rebuild from immutable events, as known by dated correction events. Never post review rows."""
    portfolio.validate()
    iso_day(as_of)
    ins = {i.security_id: i for i in instruments}
    if len(ins) != len(instruments):
        raise ValueError("Duplicate security registration")
    for i in instruments:
        i.validate()
        if i.portfolio_id != portfolio.id:
            raise ValueError("Cross-portfolio instrument")
    ledger = Ledger()
    rows = sorted((e for e in events if e.effective <= as_of), key=lambda e: e.order)
    seen: dict[str, Event] = {}
    seen_order: set[tuple[str, int]] = set()
    for e in rows:
        e.structural_validate()
        if e.portfolio_id != portfolio.id:
            raise ValueError("Cross-portfolio event")
        if e.id in seen:
            if e != seen[e.id]:
                raise ValueError("Conflicting event ID")
            continue
        if (e.effective, e.sequence) in seen_order:
            raise ValueError("Duplicate chronological sequence")
        seen_order.add((e.effective, e.sequence))
        if e.kind == "reverse" and e.state == "Verified":
            prior = seen.get(e.reversal_of or "")
            if (
                prior is None
                or prior.kind == "reverse"
                or prior.id in ledger.reversed_ids
                or not e.note.strip()
            ):
                raise ValueError("Reversal requires an earlier unreversed event and reason")
            if (
                any(
                    (
                        e.security_id,
                        e.currency,
                        e.regime,
                        e.quantity_text,
                        e.price_text,
                        e.amount_text,
                        e.target_currency,
                        e.target_regime,
                        e.target_amount_text,
                    )
                )
                or decimal_value(e.fee_text) != 0
            ):
                raise ValueError("Reversal must not include a new transaction")
            ledger.reversed_ids.add(prior.id)
        elif e.reversal_of is not None:
            raise ValueError("Only a verified reversal may reference an earlier event")
        seen[e.id] = e
    with localcontext() as ctx:
        ctx.prec = PRECISION
        for e in seen.values():
            if e.id in ledger.reversed_ids or (e.kind == "reverse" and e.state == "Verified"):
                continue
            if e.state in NON_POSTING:
                ledger.issues.append(f"{e.id}: {e.state} {e.kind} — {e.note or 'not posted'}")
                continue
            if e.kind not in KINDS:
                raise ValueError("Unsupported transaction type; record as Unsupported instead")
            try:
                _post(ledger, e, ins)
            except ValueError as exc:
                raise ValueError(f"{e.id}: {exc}") from exc
            ledger.active_ids.append(e.id)
    return ledger


def _post(ledger: Ledger, e: Event, ins: dict[str, Instrument]) -> None:
    if not all(e.key):
        raise ValueError("Currency and denomination required")
    fee = decimal_value(e.fee_text)
    if fee < 0:
        raise ValueError("Fee cannot be negative")
    if e.kind not in ("buy", "sell", "fx") and fee != 0:
        raise ValueError("Enter standalone fee/tax or include fee on a trade/FX")
    if e.kind != "fx" and any((e.target_currency, e.target_regime, e.target_amount_text)):
        raise ValueError("Target fields valid only for FX")
    if e.kind not in ("buy", "sell", "split") and (
        e.quantity_text is not None or e.price_text is not None
    ):
        raise ValueError("Quantity and price valid only for trades/splits")
    if e.kind in ("buy", "sell", "split") and e.amount_text is not None:
        raise ValueError("Trade/split amount derived from quantity and price")
    if e.kind in SECURITY_EVENTS:
        instrument = ins.get(e.security_id or "")
        if instrument is None or instrument.key != e.key:
            raise ValueError("Register a compatible cash equity/ETF and currency regime first")
    elif e.security_id is not None:
        raise ValueError("Security not applicable to this cash event")
    if e.kind in EXTERNAL:
        amount = positive(e.amount_text, "Cash amount")
        if e.kind == "opening_cash" and e.key in ledger.cash:
            raise ValueError("Opening balance must precede activity in this currency")
        signed = -amount if e.kind in ("withdrawal", "transfer_out") else amount
        _cash(ledger, e.key, signed)
        ledger.flows.append(CashFlow(e.id, e.effective, e.sequence, e.key, signed))
    elif e.kind in ("fee", "tax", "dividend"):
        amount = positive(e.amount_text, "Cash amount")
        if e.kind == "dividend":
            _cash(ledger, e.key, amount)
            _add(ledger.income, e.key, amount)
        else:
            _cash(ledger, e.key, -amount)
            _add(ledger.expenses, e.key, amount)
    elif e.kind == "fx":
        amount = positive(e.amount_text, "Sold cash")
        target = positive(e.target_amount_text, "Received cash")
        key = (e.target_currency, e.target_regime)
        if key == e.key or not all(key):
            raise ValueError("Explicit different FX currency/regime required")
        if e.currency == e.target_currency:
            raise ValueError(
                "Same-currency denomination change requires a separately sourced policy"
            )
        _cash(ledger, e.key, -amount - fee)
        _cash(ledger, key, target)
        _add(ledger.expenses, e.key, fee)
        ledger.traces.append(
            CalculationTrace(
                "PF.FX",
                "received cash / sold cash",
                f"{target} / {amount}",
                target / amount,
                f"{key[0]}/{e.currency}",
                MetricStatus.READY,
                e.effective,
                (
                    TraceOperand("received", target, key[0], (e.id,), e.effective, e.source),
                    TraceOperand("sold", amount, e.currency, (e.id,), e.effective, e.source),
                ),
            )
        )
    else:
        sid = e.security_id or ""
        h = ledger.holdings.get(sid, Holding(sid, e.key, ZERO, ZERO))
        qty = positive(e.quantity_text, "Quantity / split numerator")
        price = positive(e.price_text, "Price / split denominator")
        lineage = h.event_ids + (e.id,)
        if e.kind == "buy":
            cost = qty * price + fee
            _cash(ledger, e.key, -cost)
            ledger.holdings[sid] = Holding(sid, e.key, h.quantity + qty, h.basis + cost, lineage)
        elif e.kind == "sell":
            if qty > h.quantity or h.quantity <= 0:
                raise ValueError("Insufficient units; short sales forbidden")
            proceeds = qty * price - fee
            if proceeds < 0:
                raise ValueError("Sale fees exceed gross proceeds")
            basis = h.basis if qty == h.quantity else h.basis * qty / h.quantity
            realized = proceeds - basis
            _cash(ledger, e.key, proceeds)
            _add(ledger.realized, e.key, realized)
            ledger.holdings[sid] = Holding(sid, e.key, h.quantity - qty, h.basis - basis, lineage)
            ledger.traces.append(
                CalculationTrace(
                    "PF.REALIZED",
                    "net sale proceeds − WAC allocated basis",
                    f"({qty} × {price} − {fee}) − ({h.basis} × {qty} / {h.quantity})",
                    realized,
                    e.currency,
                    MetricStatus.READY,
                    e.effective,
                    (
                        TraceOperand(
                            "quantity sold", qty, "shares", (e.id,), e.effective, e.source
                        ),
                        TraceOperand(
                            "sale price",
                            price,
                            e.currency + "/share",
                            (e.id,),
                            e.effective,
                            e.source,
                        ),
                        TraceOperand("sale fee", fee, e.currency, (e.id,), e.effective, e.source),
                        TraceOperand("pre-sale total basis", h.basis, e.currency, h.event_ids),
                        TraceOperand("pre-sale units", h.quantity, "shares", h.event_ids),
                        TraceOperand("allocated basis", basis, e.currency, lineage),
                        TraceOperand("net proceeds", proceeds, e.currency, (e.id,)),
                    ),
                )
            )
        elif e.kind == "split":
            if h.quantity <= 0:
                raise ValueError("No holding to split")
            ledger.holdings[sid] = Holding(sid, e.key, h.quantity * qty / price, h.basis, lineage)
        else:
            raise ValueError("Unsupported event")


@dataclass(frozen=True)
class Mark:
    security_id: str
    date: str
    price: Decimal | None
    currency: CurrencyKey
    observation_id: str = ""
    source: str = ""
    status: MetricStatus = MetricStatus.NA
    reason: str = ""


@dataclass(frozen=True)
class Translation:
    amount: Decimal | None
    source_ids: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class HoldingValue:
    holding: Holding
    mark: Mark
    market_value: Decimal | None
    base_value: Decimal | None
    unrealized: Decimal | None
    translation: Translation


@dataclass(frozen=True)
class Valuation:
    as_of: str
    holdings: tuple[HoldingValue, ...]
    covered_amount: Decimal
    nav: CalculationTrace
    external_flows: CalculationTrace
    pnl: CalculationTrace
    cash_base: Decimal | None
    issues: tuple[str, ...]


@dataclass(frozen=True)
class FlowBoundary:
    event_id: str
    date: str
    sequence: int
    flow: Decimal | None
    before: Decimal | None
    after: Decimal | None
    source_ids: tuple[str, ...] = ()
    source: str = ""


def exact_twr(
    start: Decimal | None,
    end: Decimal | None,
    flows: list[FlowBoundary],
    *,
    as_of: str,
    initial_ids: tuple[str, ...] = (),
    end_ids: tuple[str, ...] = (),
    extra_issues: tuple[str, ...] = (),
) -> CalculationTrace:
    """Link valuation subperiods only with complete verified external-flow boundaries."""
    operands = [
        TraceOperand("starting NAV", start, "base currency", initial_ids),
        TraceOperand("ending NAV", end, "base currency", end_ids, as_of),
    ]
    reasons = list(extra_issues)
    parts: list[str] = []
    previous = start
    total = Decimal(1)
    if start is None or end is None or start <= 0 or end <= 0:
        reasons.append("Start and end NAV must be complete and positive")
    with localcontext() as ctx:
        ctx.prec = PRECISION
        for flow in sorted(flows, key=lambda f: (f.date, f.sequence, f.event_id)):
            operands.extend(
                (
                    TraceOperand(
                        "before external flow",
                        flow.before,
                        "base currency",
                        flow.source_ids,
                        flow.date,
                        flow.source,
                    ),
                    TraceOperand(
                        "external flow",
                        flow.flow,
                        "base currency",
                        (flow.event_id, *flow.source_ids),
                        flow.date,
                        flow.source,
                    ),
                    TraceOperand(
                        "after external flow",
                        flow.after,
                        "base currency",
                        flow.source_ids,
                        flow.date,
                        flow.source,
                    ),
                )
            )
            if (
                previous is None
                or previous <= 0
                or flow.before is None
                or flow.after is None
                or flow.flow is None
                or flow.before <= 0
                or flow.after <= 0
                or flow.after != flow.before + flow.flow
                or not flow.source
            ):
                reasons.append(
                    f"{flow.event_id}: verified matching before/after flow valuation required"
                )
            else:
                total *= flow.before / previous
                parts.append(f"({flow.before}/{previous})")
            previous = flow.after
        if previous is not None and previous > 0 and end is not None and end > 0:
            total *= end / previous
            parts.append(f"({end}/{previous})")
        value = None if reasons else total - 1
    return CalculationTrace(
        "PF.TWR",
        "product of subperiod ending NAV / beginning NAV − 1",
        " × ".join(parts) + " − 1" if parts else "N/A",
        value,
        "fraction",
        MetricStatus.READY if value is not None else MetricStatus.NA,
        as_of,
        tuple(operands),
        tuple(reasons),
    )


def drawdown(values: list[tuple[str, Decimal | None]], *, as_of: str) -> CalculationTrace:
    """Observed points only; missing or nonpositive inputs invalidate sample."""
    dates = [d for d, _ in values]
    if (
        len(values) < 2
        or len(set(dates)) != len(dates)
        or any(v is None or v <= 0 for _, v in values)
    ):
        return CalculationTrace(
            "PF.DRAWDOWN",
            "min(value / previous peak − 1)",
            "N/A",
            None,
            "fraction",
            MetricStatus.NA,
            as_of,
            warnings=("At least two complete comparable dated NAV points required",),
        )
    peak = ZERO
    worst = ZERO
    ops = []
    for day, val in sorted(values):
        assert val is not None
        peak = max(peak, val)
        worst = min(worst, val / peak - 1)
        ops.append(TraceOperand("observed NAV", val, "base currency", date=day))
    return CalculationTrace(
        "PF.DRAWDOWN",
        "min(value / previous peak − 1)",
        "See dated NAV operands",
        worst,
        "fraction",
        MetricStatus.QUALIFIED,
        as_of,
        tuple(ops),
        ("NAV drawdown only; external flows may distort it. Not return-series drawdown.",),
    )
