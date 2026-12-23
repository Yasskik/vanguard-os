"""Forward, equal-capital opportunity scenarios. Pure Decimal, no market access or recommendations."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal, localcontext
from typing import Any

from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace import FormulaTrace, TraceNode, TraceOperation, build_trace

MODEL_VERSION = "1.0.0"
SCENARIOS = ("Adverse", "Base", "Favorable")
ASSETS = ("Equity", "Gold", "Silver", "Treasury bill", "Treasury bond", "Cash", "Deposit")
ACCESS = ("Verified available", "Benchmark only", "Unknown", "Unavailable")
D = Decimal
ZERO = D(0)
ONE = D(1)
PRECISION = 34


def canonical(obj: object) -> str:
    return json.dumps(
        obj,
        default=lambda v: (
            format(v, "f")
            if isinstance(v, Decimal)
            else asdict(v)
            if is_dataclass(v) and not isinstance(v, type)
            else str(v)
        ),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def day(raw: str) -> date:
    result = date.fromisoformat(raw)
    if result.isoformat() != raw:
        raise ValueError("Use exact ISO dates (YYYY-MM-DD)")
    return result


def numeric(raw: str) -> Decimal:
    # Bound exponent, length and scale before any formatting or arithmetic.
    if not re.fullmatch(r"[+-]?[0-9]{1,24}(?:\.[0-9]{1,24})?", raw.strip()):
        raise ValueError("Use a finite decimal, maximum 24 whole and fractional digits")
    return D(raw.strip())


def validate_number(value: Decimal, label: str, *, negative: bool = False) -> Decimal:
    if (
        not isinstance(value, Decimal)
        or not value.is_finite()
        or abs(value) > D("1e24")
        or value.as_tuple().exponent < -24  # type: ignore[operator]
        or (not negative and value < ZERO)
    ):
        raise ValueError(f"{label}: invalid decimal")
    return value


def required_text(value: str, label: str, limit: int = 1000) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{label}: required (maximum {limit} characters)")
    return value


@dataclass(frozen=True)
class Input:
    value: Decimal | None
    source: str = ""
    as_of: str = ""
    kind: str = "Assumption"
    observation_id: str = ""

    def require(self, label: str, cutoff: str, *, negative: bool = False) -> Decimal:
        if self.value is None:
            raise ValueError(f"{label}: missing, not zero")
        validate_number(self.value, label, negative=negative)
        if self.kind not in ("Assumption", "Observed"):
            raise ValueError(f"{label}: unknown input type")
        required_text(self.source, f"{label} source/rationale")
        if day(self.as_of) > day(cutoff):
            raise ValueError(f"{label}: evidence dated after analysis")
        if self.observation_id and self.kind != "Observed":
            raise ValueError(f"{label}: observation link must be labelled Observed")
        return self.value


@dataclass(frozen=True)
class FX:
    # Always local currency units / one base currency unit. No inversion or regime inference.
    rate: Input
    local_currency: str
    local_regime: str
    base_currency: str
    base_regime: str
    date: str


@dataclass(frozen=True)
class CashFlow:
    date: str
    kind: str  # Income or Cost (positive magnitude)
    label: str
    amount: Input
    basis: str  # Per unit or Fixed
    fx: FX | None = None


@dataclass(frozen=True)
class Scenario:
    name: str
    exit_price: Input
    exit_fee: Input
    tax: Input
    exit_fx: FX | None = None
    cashflows: tuple[CashFlow, ...] = ()
    term_interest: Input | None = None  # exact term rate, not annualized


@dataclass(frozen=True)
class Asset:
    id: str
    name: str
    kind: str
    currency: str
    regime: str
    unit: str
    quantity_step: Decimal
    access: str
    access_note: str
    risks: str
    entry_price: Input
    entry_fee: Input
    entry_premium: Input
    entry_fx: FX | None
    scenarios: tuple[Scenario, ...]
    purity: Decimal | None = None
    face: Input | None = None
    maturity: str = ""
    coupon_note: str = ""
    schedule_confirmed: bool = False
    security_id: str = ""
    valuation_ref: str = ""
    benchmark_yield: Input | None = None
    coupon_dates: tuple[str, ...] = ()


@dataclass(frozen=True)
class Comparison:
    title: str
    as_of: str
    start: str
    end: str
    base_currency: str
    base_regime: str
    budget: Decimal
    assets: tuple[Asset, ...]
    inflation: tuple[Input | None, ...] = (None, None, None)
    benchmark_asset_id: str = ""
    equity_asset_id: str = ""
    owner_view: str = "No view"

    def validate(self) -> None:
        required_text(self.title, "Comparison title", 180)
        required_text(self.owner_view, "Owner assessment", 3000)
        if not day(self.as_of) <= day(self.start) < day(self.end):
            raise ValueError(
                "Analysis date must precede or equal start, and start must precede end"
            )
        if (day(self.end) - day(self.start)).days > 366 * 5:
            raise ValueError("Maximum comparison horizon is five years")
        if validate_number(self.budget, "Equal initial budget") <= ZERO:
            raise ValueError("Initial budget must be positive")
        currency_regime(self.base_currency, self.base_regime)
        if not 1 <= len(self.assets) <= 20 or len({a.id for a in self.assets}) != len(self.assets):
            raise ValueError("Use 1–20 uniquely identified assets")
        if any(tuple(s.name for s in a.scenarios) != SCENARIOS for a in self.assets):
            raise ValueError("Each asset needs three distinct named scenarios")
        if len(self.inflation) != len(SCENARIOS):
            raise ValueError("Use exactly three inflation scenario slots")
        ids = {a.id for a in self.assets}
        if self.benchmark_asset_id and self.benchmark_asset_id not in ids:
            raise ValueError("Selected benchmark not in comparison")
        if self.equity_asset_id and not any(
            a.id == self.equity_asset_id and a.kind == "Equity" for a in self.assets
        ):
            raise ValueError("Selected researched equity not in comparison")
        if self.benchmark_asset_id and self.benchmark_asset_id == self.equity_asset_id:
            raise ValueError("Select distinct stock and benchmark")


def currency_regime(currency: str, regime: str) -> None:
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Currency requires three uppercase letters")
    required_text(regime, "Currency denomination/regime", 80)


@dataclass(frozen=True)
class Result:
    asset_id: str
    name: str
    scenario: str
    access: str
    status: MetricStatus
    quantity: Decimal | None = None
    residual: Decimal | None = None
    entry_outlay: Decimal | None = None
    exit_proceeds: Decimal | None = None
    flows_base: Decimal | None = None
    terminal: Decimal | None = None
    hpr: Decimal | None = None
    local_hpr: Decimal | None = None
    annualized: Decimal | None = None
    real: Decimal | None = None
    warnings: tuple[str, ...] = ()
    traces: tuple[FormulaTrace, ...] = ()
    exit_fx: Decimal | None = None
    exit_cost_local: Decimal | None = None

    @property
    def actionable(self) -> bool:
        return (
            self.status is MetricStatus.READY
            and self.access == "Verified available"
            and self.terminal is not None
        )


@dataclass(frozen=True)
class Relative:
    scenario: str
    stock: str
    benchmark: str
    spread: Decimal | None
    break_even: Decimal | None
    warning: str = ""
    traces: tuple[FormulaTrace, ...] = ()


@dataclass(frozen=True)
class Evaluation:
    rows: tuple[Result, ...]
    relative: tuple[Relative, ...]


def quote_node(key: str, label: str, q: Input, unit: str) -> TraceNode:
    return TraceNode(
        key,
        label,
        q.value,
        unit,
        TraceOperation.OBSERVED if q.kind == "Observed" else TraceOperation.ASSUMPTION,
        source_ids=(q.observation_id,) if q.observation_id else (),
        as_of=q.as_of,
        note=q.source,
    )


def fx_rate(c: Comparison, a: Asset, fx: FX | None, date_: str, label: str) -> Decimal:
    if (a.currency, a.regime) == (c.base_currency, c.base_regime):
        if fx is not None and (
            fx.date != date_
            or fx.rate.require(label, c.as_of) != ONE
            or (fx.local_currency, fx.local_regime, fx.base_currency, fx.base_regime)
            != (a.currency, a.regime, c.base_currency, c.base_regime)
        ):
            raise ValueError(f"{label}: same-currency identity mismatch")
        return ONE
    if a.currency == c.base_currency:
        raise ValueError(f"{label}: incompatible denomination/regime")
    if fx is None:
        raise ValueError(f"{label}: missing dated FX")
    if (fx.local_currency, fx.local_regime, fx.base_currency, fx.base_regime, fx.date) != (
        a.currency,
        a.regime,
        c.base_currency,
        c.base_regime,
        date_,
    ):
        raise ValueError(f"{label}: FX direction, regime or date mismatch")
    rate = fx.rate.require(label, c.as_of)
    if rate <= ZERO:
        raise ValueError(f"{label}: FX must be positive")
    if fx.rate.kind == "Observed" and fx.rate.as_of != date_:
        raise ValueError(f"{label}: observed FX requires exact cash-flow date")
    return rate


def _validate_asset(c: Comparison, a: Asset) -> None:
    required_text(a.id, "Asset ID", 80)
    required_text(a.name, "Instrument name", 180)
    if a.kind not in ASSETS or a.access not in ACCESS:
        raise ValueError("Unknown asset or access status")
    required_text(a.access_note, "Access evidence / constraint")
    required_text(a.risks, "Liquidity / risk disclosure")
    currency_regime(a.currency, a.regime)
    if validate_number(a.quantity_step, "Quantity step") <= ZERO:
        raise ValueError("Quantity step must be positive")
    required_text(a.unit, "Price/quantity unit", 60)
    if tuple(s.name for s in a.scenarios) != SCENARIOS:
        raise ValueError("Use Adverse, Base, Favorable scenarios exactly once")
    if a.kind in ("Gold", "Silver"):
        if a.unit not in ("gram", "troy ounce"):
            raise ValueError("Physical metal requires gram or troy ounce")
        if a.purity is None or not ZERO < validate_number(a.purity, "Purity") <= ONE:
            raise ValueError("Physical bullion purity fraction required (0 < purity ≤ 1)")
    if a.kind.startswith("Treasury"):
        if a.face is None or a.face.require("Face value per unit", c.as_of) <= ZERO:
            raise ValueError("Positive face value required; quoted yield is not HPR")
        if not a.maturity or day(a.maturity) < day(c.end):
            raise ValueError(
                "Treasury matures before the selected horizon; choose matching horizon"
            )
        if a.kind == "Treasury bill" and a.maturity != c.end:
            raise ValueError("Bill must redeem at selected horizon; use matched maturity")
        required_text(a.coupon_note, "Coupon / price basis (dirty price includes accrued interest)")
        if not a.schedule_confirmed:
            raise ValueError("Confirm complete coupon schedule or explicit no coupons")
        if a.kind == "Treasury bill" and a.coupon_dates:
            raise ValueError("A Treasury bill has no coupon schedule")
        if len(set(a.coupon_dates)) != len(a.coupon_dates) or any(
            not day(c.start) < day(d) <= day(c.end) for d in a.coupon_dates
        ):
            raise ValueError("Coupon dates must be unique and within holding period")


def _calculate(c: Comparison, a: Asset, s: Scenario, issue: tuple[str, ...]) -> Result:
    """Return one immutable calculation with exact operands; no independent UI calculation."""
    warnings = list(issue)
    try:
        _validate_asset(c, a)
        if issue:
            raise ValueError("Linked source unavailable, stale or incompatible")
        if a.access in ("Unknown", "Unavailable", "Benchmark only"):
            warnings.append(f"{a.access}: illustration only; no verified market access or ranking")
        if a.benchmark_yield is not None:
            a.benchmark_yield.require(
                "Quoted yield (benchmark context only)", c.as_of, negative=True
            )
            warnings.append(
                "Quoted yield retained as context, never treated as holding-period return"
            )
        price = a.entry_price.require("Entry price per unit", c.as_of)
        premium = a.entry_premium.require("Entry premium per unit (not already included)", c.as_of)
        fee = a.entry_fee.require("Entry fixed costs including any entry tax", c.as_of)
        xfee = s.exit_fee.require("Exit costs", c.as_of)
        tax = s.tax.require("Exit/distribution taxes (explicit total local)", c.as_of)
        if price <= ZERO:
            raise ValueError("Entry price must be positive")
        if a.entry_price.kind == "Observed" and (day(c.start) - day(a.entry_price.as_of)).days > 7:
            raise ValueError("Stale: observed entry price older than seven days at purchase")
        if a.kind not in ("Gold", "Silver") and premium != ZERO:
            raise ValueError("Separate dealer premium supported only for physical metal")
        if a.kind in ("Cash", "Deposit") and price != ONE:
            raise ValueError("Cash/deposit entry price must be one local currency unit")
        ex = fx_rate(c, a, a.entry_fx, c.start, "Entry FX")
        tx = fx_rate(c, a, s.exit_fx, c.end, "Terminal FX")
        if a.kind.startswith("Treasury") and a.maturity == c.end:
            assert a.face is not None
            exit_price = a.face.require("Redemption per unit", c.as_of)
            if s.exit_price.value is not None and s.exit_price.value != exit_price:
                raise ValueError(
                    "At maturity use face redemption, not arbitrary terminal market price"
                )
            exit_q = a.face
            exit_formula = "Face value redemption at maturity"
        elif a.kind in ("Cash", "Deposit"):
            if s.term_interest is None:
                raise ValueError(
                    "Explicit total term interest rate required, including zero for cash"
                )
            interest = s.term_interest.require("Total term interest rate", c.as_of, negative=True)
            if interest < -ONE or (a.kind == "Cash" and interest != ZERO):
                raise ValueError("Invalid cash/deposit total term interest")
            exit_price = ONE + interest
            if s.exit_price.value is not None:
                raise ValueError("Deposit/cash terminal value derives from explicit term rate")
            exit_q = Input(exit_price, "One local unit plus explicit total term interest", c.as_of)
            exit_formula = "1 + total term interest"
        else:
            exit_price = s.exit_price.require(
                "Assumed terminal market sell price per unit", c.as_of
            )
            if s.exit_price.kind != "Assumption":
                raise ValueError("Forward terminal market price must be an explicit assumption")
            exit_q = s.exit_price
            exit_formula = "Assumed market sale price, not intrinsic value or quoted yield"
        if a.kind in ("Gold", "Silver", "Treasury bill") and any(
            f.kind == "Income" for f in s.cashflows
        ):
            raise ValueError("This asset has no modeled cash distributions")
        if a.kind == "Treasury bond":
            coupons = tuple(f.date for f in s.cashflows if f.kind == "Income")
            if sorted(coupons) != sorted(a.coupon_dates) or any(
                f.basis != "Per unit" for f in s.cashflows if f.kind == "Income"
            ):
                raise ValueError("Each confirmed coupon date requires one per-unit cash flow")
        if len(s.cashflows) > 60:
            raise ValueError("Maximum 60 dated cash flows per scenario")
        if a.kind in ("Cash", "Deposit") and s.cashflows:
            raise ValueError("Cash/deposit modeled by exact term rate and exit costs only")
        b, local = c.base_currency, a.currency
        nodes: list[TraceNode] = [
            TraceNode(
                "budget", "Equal initial capital", c.budget, b, TraceOperation.INPUT, as_of=c.start
            ),
            quote_node("price", "Entry price", a.entry_price, f"{local}/{a.unit}"),
            quote_node(
                "premium", "Entry premium (additional)", a.entry_premium, f"{local}/{a.unit}"
            ),
            quote_node("entryfee", "Entry costs", a.entry_fee, local),
            TraceNode(
                "entryfx",
                "Entry FX local/base",
                ex,
                f"{local}/{b}",
                (
                    TraceOperation.OBSERVED
                    if a.entry_fx.rate.kind == "Observed"
                    else TraceOperation.ASSUMPTION
                )
                if a.entry_fx
                else TraceOperation.INPUT,
                source_ids=(a.entry_fx.rate.observation_id,)
                if a.entry_fx and a.entry_fx.rate.observation_id
                else (),
                as_of=c.start,
                note=a.entry_fx.rate.source if a.entry_fx else "Same currency and regime; identity",
            ),
            TraceNode("step", "Allowed quantity increment", a.quantity_step, a.unit),
        ]

        def intermediate(
            key: str,
            label: str,
            value: Decimal,
            unit: str,
            expr: str,
            children: tuple[str, ...],
            date_: str = c.end,
        ) -> None:
            nodes.append(
                TraceNode(
                    key,
                    label,
                    value,
                    unit,
                    TraceOperation.INTERMEDIATE,
                    expr,
                    children,
                    as_of=date_,
                )
            )

        available = c.budget * ex - fee
        unit_cost = price + premium
        if available < ZERO:
            raise ValueError("Entry costs exceed initial capital")
        # Division uses explicit precision; conservative fit check protects against rounding overspend.
        qty = (available / unit_cost / a.quantity_step).to_integral_value(
            rounding=ROUND_FLOOR
        ) * a.quantity_step
        local_outlay = qty * unit_cost + fee
        if qty > ZERO and local_outlay > c.budget * ex:
            qty -= a.quantity_step
            local_outlay = qty * unit_cost + fee
        if qty <= ZERO:
            raise ValueError("Initial budget cannot buy the minimum allowed quantity")
        outlay = local_outlay / ex
        residual = c.budget - outlay
        if residual < ZERO:
            raise ValueError("Entry outlay exceeds budget")
        intermediate(
            "qty",
            "Acquired quantity",
            qty,
            a.unit,
            "floor((budget * entryfx - entryfee) / (price + premium) / step) * step",
            ("budget", "entryfx", "entryfee", "price", "premium", "step"),
            c.start,
        )
        intermediate(
            "localoutlay",
            "Total local entry outlay",
            local_outlay,
            local,
            "qty * (price + premium) + entryfee",
            ("qty", "price", "premium", "entryfee"),
            c.start,
        )
        intermediate(
            "outlay",
            "Base entry outlay",
            outlay,
            b,
            "localoutlay / entryfx",
            ("localoutlay", "entryfx"),
            c.start,
        )
        intermediate(
            "residual",
            "Uninvested base cash (no interest)",
            residual,
            b,
            "budget - outlay",
            ("budget", "outlay"),
            c.start,
        )
        if a.kind in ("Cash", "Deposit"):
            assert s.term_interest is not None
            nodes.append(
                quote_node(
                    "termrate", "Total term interest (not annual rate)", s.term_interest, "fraction"
                )
            )
            intermediate(
                "exitprice",
                "Terminal value per unit",
                exit_price,
                f"{local}/{a.unit}",
                "1 + termrate",
                ("termrate",),
            )
        else:
            nodes.append(quote_node("exitprice", exit_formula, exit_q, f"{local}/{a.unit}"))
        nodes += [
            quote_node("exitfee", "Exit costs", s.exit_fee, local),
            quote_node("tax", "Explicit total local taxes paid at exit", s.tax, local),
            TraceNode(
                "exitfx",
                "Terminal FX local/base",
                tx,
                f"{local}/{b}",
                (
                    TraceOperation.OBSERVED
                    if s.exit_fx.rate.kind == "Observed"
                    else TraceOperation.ASSUMPTION
                )
                if s.exit_fx
                else TraceOperation.INPUT,
                source_ids=(s.exit_fx.rate.observation_id,)
                if s.exit_fx and s.exit_fx.rate.observation_id
                else (),
                as_of=c.end,
                note=s.exit_fx.rate.source if s.exit_fx else "Same currency and regime; identity",
            ),
        ]
        exit_local = qty * exit_price - xfee - tax
        exit_base = exit_local / tx
        intermediate(
            "exitlocal",
            "Net local exit proceeds",
            exit_local,
            local,
            "qty * exitprice - exitfee - tax",
            ("qty", "exitprice", "exitfee", "tax"),
        )
        intermediate(
            "exitbase",
            "Net base exit proceeds",
            exit_base,
            b,
            "exitlocal / exitfx",
            ("exitlocal", "exitfx"),
        )
        total_local = ZERO
        total_base = ZERO
        flow_ids: list[str] = []
        local_ids: list[str] = []
        for i, f in enumerate(sorted(s.cashflows, key=lambda flow: flow.date)):
            if not day(c.start) < day(f.date) <= day(c.end):
                raise ValueError("Cash-flow date outside holding period")
            if f.kind not in ("Income", "Cost") or f.basis not in ("Per unit", "Fixed"):
                raise ValueError("Cash-flow kind or basis invalid")
            required_text(f.label, "Cash-flow label", 180)
            fv = f.amount.require(f"{f.label} amount", c.as_of)
            if f.amount.kind != "Assumption":
                raise ValueError(
                    "Forward cash flows must be explicit assumptions (including contractual receipts)"
                )
            fr = fx_rate(c, a, f.fx, f.date, f"{f.label} FX")
            prefix = f"flow{i}"
            nodes.append(
                quote_node(
                    prefix + "amount",
                    f.label,
                    f.amount,
                    local if f.basis == "Fixed" else f"{local}/{a.unit}",
                )
            )
            nodes.append(
                TraceNode(
                    prefix + "fx",
                    f"{f.label} FX",
                    fr,
                    f"{local}/{b}",
                    (
                        TraceOperation.OBSERVED
                        if f.fx.rate.kind == "Observed"
                        else TraceOperation.ASSUMPTION
                    )
                    if f.fx
                    else TraceOperation.INPUT,
                    source_ids=(f.fx.rate.observation_id,)
                    if f.fx and f.fx.rate.observation_id
                    else (),
                    as_of=f.date,
                    note=f.fx.rate.source if f.fx else "Identity",
                )
            )
            amount = (
                fv * (qty if f.basis == "Per unit" else ONE) * (ONE if f.kind == "Income" else -ONE)
            )
            base_amount = amount / fr
            expr = (
                ("-" if f.kind == "Cost" else "")
                + prefix
                + "amount"
                + (" * qty" if f.basis == "Per unit" else "")
            )
            intermediate(
                prefix + "local",
                f"{f.label} local",
                amount,
                local,
                expr,
                (prefix + "amount", "qty") if f.basis == "Per unit" else (prefix + "amount",),
                f.date,
            )
            intermediate(
                prefix + "base",
                f"{f.label} base",
                base_amount,
                b,
                prefix + "local / " + prefix + "fx",
                (prefix + "local", prefix + "fx"),
                f.date,
            )
            total_local += amount
            total_base += base_amount
            local_ids.append(prefix + "local")
            flow_ids.append(prefix + "base")
        # No borrowing: each intermediate cost must be covered by residual/received base cash.
        running = residual
        by_day: dict[str, Decimal] = {}
        for node in nodes:
            if node.id in flow_ids:
                assert node.value is not None
                by_day[node.as_of] = by_day.get(node.as_of, ZERO) + node.value
        for dt, amount in sorted(by_day.items()):
            running += amount
            if dt < c.end and running < ZERO:
                raise ValueError(
                    "Dated costs exceed residual and received base cash; no borrowing assumed"
                )
        intermediate(
            "flows",
            "Dated base distributions less costs",
            total_base,
            b,
            "sum(dated base cash flows)",
            tuple(flow_ids),
        )
        intermediate(
            "localflows",
            "Dated local distributions less costs",
            total_local,
            local,
            "sum(dated local cash flows)",
            tuple(local_ids),
        )
        terminal = residual + exit_base + total_base
        if terminal < ZERO:
            raise ValueError("Negative terminal wealth would require additional capital")
        hpr = terminal / c.budget - ONE
        local_hpr = (exit_local + total_local) / local_outlay - ONE
        intermediate(
            "terminal",
            "Net terminal base wealth",
            terminal,
            b,
            "residual + exitbase + flows",
            ("residual", "exitbase", "flows"),
        )
        intermediate(
            "hpr",
            "Net base holding-period return",
            hpr,
            "fraction",
            "terminal / budget - 1",
            ("terminal", "budget"),
        )
        days = (day(c.end) - day(c.start)).days
        nodes.append(TraceNode("days", "Actual elapsed days", D(days), "days"))
        annual = (ONE + hpr) ** (D(365) / D(days)) - ONE if days >= 90 else None
        if annual is None:
            warnings.append("Annualization suppressed for a holding period shorter than 90 days")
        inflation = c.inflation[SCENARIOS.index(s.name)]
        real = None
        if inflation is not None:
            try:
                inf = inflation.require(
                    "Matching cumulative base inflation fraction", c.as_of, negative=True
                )
                if inf <= -ONE:
                    raise ValueError("Cumulative inflation must exceed -100%")
                real = (ONE + hpr) / (ONE + inf) - ONE
                nodes.append(
                    quote_node(
                        "inflation",
                        "Cumulative base inflation (same horizon)",
                        inflation,
                        "fraction",
                    )
                )
            except ValueError as exc:
                warnings.append(str(exc))
        # One authoritative DAG per metric, with precise dependencies and runtime values.
        status = MetricStatus.READY if a.access == "Verified available" else MetricStatus.QUALIFIED
        deps = tuple(dict.fromkeys(x for n in nodes for x in n.source_ids)) + (
            (a.valuation_ref,) if a.valuation_ref else ()
        )
        digest = hashlib.sha256(canonical(asdict(c)).encode()).hexdigest()

        def trace(
            metric: str, value: Decimal | None, unit: str, expr: str, children: tuple[str, ...]
        ) -> FormulaTrace:
            return build_trace(
                metric,
                MODEL_VERSION,
                status if value is not None else MetricStatus.NA,
                value,
                unit,
                expr,
                tuple(nodes),
                as_of=c.end,
                scope=f"{a.name} · {s.name} · {c.start} → {c.end} · {b}/{c.base_regime}",
                dependencies=deps,
                warnings=tuple(warnings),
                input_hash=digest,
                root_children=children,
            )

        traces = (
            trace("OPP.QUANTITY", qty, a.unit, "qty", ("qty",)),
            trace("OPP.RESIDUAL", residual, b, "budget - outlay", ("budget", "outlay")),
            trace(
                "OPP.WEALTH",
                terminal,
                b,
                "residual + exitbase + flows",
                ("residual", "exitbase", "flows"),
            ),
            trace("OPP.HPR", hpr, "fraction", "terminal / budget - 1", ("terminal", "budget")),
            trace(
                "OPP.LOCAL_HPR",
                local_hpr,
                "fraction",
                "(exitlocal + localflows) / localoutlay - 1",
                ("exitlocal", "localflows", "localoutlay"),
            ),
            trace(
                "OPP.ANNUALIZED",
                annual,
                "fraction",
                "(1 + hpr) ^ (365 / days) - 1 (ACT/365)",
                ("hpr", "days"),
            ),
            trace(
                "OPP.REAL",
                real,
                "fraction",
                "(1 + hpr) / (1 + inflation) - 1",
                ("hpr", "inflation") if real is not None else ("hpr",),
            ),
        )
        return Result(
            a.id,
            a.name,
            s.name,
            a.access,
            status,
            qty,
            residual,
            outlay,
            exit_base,
            total_base,
            terminal,
            hpr,
            local_hpr,
            annual,
            real,
            tuple(warnings),
            traces,
            tx,
            xfee + tax,
        )
    except (ValueError, ArithmeticError) as exc:
        warnings.append(str(exc))
        if a.access == "Benchmark only":
            warnings.append("Benchmark context only; no comparable investment HPR")
        blocked_status = (
            MetricStatus.STALE
            if any(w.startswith("Stale:") for w in warnings)
            else MetricStatus.BLOCKED
        )
        blocked = build_trace(
            "OPP.HPR",
            MODEL_VERSION,
            blocked_status,
            None,
            "fraction",
            "No valid equal-capital calculation",
            as_of=c.end,
            scope=f"{a.name} · {s.name}",
            warnings=tuple(warnings),
            complete=False,
        )
        return Result(
            a.id,
            a.name,
            s.name,
            a.access,
            blocked_status,
            warnings=tuple(warnings),
            traces=(blocked,),
        )


def evaluate(c: Comparison, source_issues: dict[str, tuple[str, ...]] | None = None) -> Evaluation:
    c.validate()
    with localcontext() as ctx:
        ctx.prec = PRECISION
        rows = tuple(
            _calculate(c, a, s, (source_issues or {}).get(a.id, ()))
            for a in c.assets
            for s in a.scenarios
        )
        rel = []
        for scenario in SCENARIOS:
            stock = next(
                (r for r in rows if r.asset_id == c.equity_asset_id and r.scenario == scenario),
                None,
            )
            benchmark = next(
                (r for r in rows if r.asset_id == c.benchmark_asset_id and r.scenario == scenario),
                None,
            )
            if stock is None or benchmark is None:
                continue
            if not stock.actionable or not benchmark.actionable:
                rel.append(
                    Relative(
                        scenario,
                        stock.name,
                        benchmark.name,
                        None,
                        None,
                        "Both candidates must have comparable returns and verified availability",
                    )
                )
                continue
            assert (
                stock.hpr is not None
                and benchmark.hpr is not None
                and benchmark.terminal is not None
            )
            assert (
                stock.quantity is not None
                and stock.residual is not None
                and stock.flows_base is not None
            )
            assert stock.exit_fx is not None and stock.exit_cost_local is not None
            spread = (stock.hpr - benchmark.hpr) * 100
            price = (
                (benchmark.terminal - stock.residual - stock.flows_base) * stock.exit_fx
                + stock.exit_cost_local
            ) / stock.quantity
            # Fixed fees/tax held constant; negative threshold is not an achievable sale price.
            warning = (
                ""
                if price >= ZERO
                else "Equality requires a negative sale price; nonnegative sale already exceeds benchmark"
            )
            be = price if price >= ZERO else None
            a = next(a for a in c.assets if a.id == stock.asset_id)
            scope = f"{stock.name} vs {benchmark.name} · {scenario}"
            traces = (
                build_trace(
                    "OPP.SPREAD",
                    MODEL_VERSION,
                    MetricStatus.READY,
                    spread,
                    "percentage points",
                    "(stock_hpr - alternate_hpr) * 100",
                    (
                        TraceNode("stock_hpr", "Stock HPR", stock.hpr, "fraction"),
                        TraceNode("alternate_hpr", "Alternative HPR", benchmark.hpr, "fraction"),
                    ),
                    scope=scope,
                    as_of=c.end,
                    dependencies=tuple(t.digest for t in (stock.traces[3], benchmark.traces[3])),
                ),
                build_trace(
                    "OPP.BREAK_EVEN",
                    MODEL_VERSION,
                    MetricStatus.READY if be is not None else MetricStatus.NA,
                    be,
                    f"{a.currency}/{a.unit}",
                    "((target - residual - received) * exitfx + exitcost) / quantity",
                    (
                        TraceNode(
                            "target",
                            "Alternative terminal wealth",
                            benchmark.terminal,
                            c.base_currency,
                        ),
                        TraceNode(
                            "residual", "Uninvested base cash", stock.residual, c.base_currency
                        ),
                        TraceNode(
                            "received", "Net base cash flows", stock.flows_base, c.base_currency
                        ),
                        TraceNode(
                            "exitfx",
                            "Stock terminal FX",
                            stock.exit_fx,
                            f"{a.currency}/{c.base_currency}",
                        ),
                        TraceNode(
                            "exitcost",
                            "Fixed exit costs and taxes",
                            stock.exit_cost_local,
                            a.currency,
                        ),
                        TraceNode("quantity", "Stock quantity", stock.quantity, a.unit),
                    ),
                    scope=scope,
                    as_of=c.end,
                    warnings=(
                        "Assumes fixed entered exit costs/taxes; no price-dependent tax solve.",
                        warning,
                    )
                    if warning
                    else ("Assumes fixed entered exit costs/taxes; no price-dependent tax solve.",),
                ),
            )
            rel.append(Relative(scenario, stock.name, benchmark.name, spread, be, warning, traces))
        return Evaluation(rows, tuple(rel))


def comparison_from_json(raw: str) -> Comparison:
    """Read our bounded inert saved schema; no dynamic constructors/evaluation."""
    if len(raw.encode("utf-8")) > 2_000_000:
        raise ValueError("Comparison input exceeds size limit")
    data: dict[str, Any] = json.loads(raw)

    def q(obj: dict[str, Any] | None) -> Input | None:
        return (
            None
            if obj is None
            else Input(
                numeric(obj["value"]) if obj["value"] is not None else None,
                obj["source"],
                obj["as_of"],
                obj["kind"],
                obj["observation_id"],
            )
        )

    def must_q(obj: dict[str, Any]) -> Input:
        result = q(obj)
        if result is None:
            raise ValueError("Missing input structure")
        return result

    def fx(obj: dict[str, Any] | None) -> FX | None:
        return (
            None
            if obj is None
            else FX(
                must_q(obj["rate"]),
                obj["local_currency"],
                obj["local_regime"],
                obj["base_currency"],
                obj["base_regime"],
                obj["date"],
            )
        )

    assets = []
    for a in data.pop("assets"):
        scenarios = []
        for s in a.pop("scenarios"):
            flows = tuple(
                CashFlow(
                    f["date"], f["kind"], f["label"], must_q(f["amount"]), f["basis"], fx(f["fx"])
                )
                for f in s["cashflows"]
            )
            scenarios.append(
                Scenario(
                    s["name"],
                    must_q(s["exit_price"]),
                    must_q(s["exit_fee"]),
                    must_q(s["tax"]),
                    fx(s["exit_fx"]),
                    flows,
                    q(s["term_interest"]),
                )
            )
        for key in ("entry_price", "entry_fee", "entry_premium"):
            a[key] = must_q(a[key])
        a["entry_fx"] = fx(a["entry_fx"])
        a["quantity_step"] = numeric(a["quantity_step"])
        a["purity"] = numeric(a["purity"]) if a["purity"] is not None else None
        a["face"] = q(a["face"])
        a["benchmark_yield"] = q(a["benchmark_yield"])
        a["coupon_dates"] = tuple(a["coupon_dates"])
        assets.append(Asset(**a, scenarios=tuple(scenarios)))
    data["budget"] = numeric(data["budget"])
    data["inflation"] = tuple(q(x) for x in data["inflation"])
    return Comparison(**data, assets=tuple(assets))
