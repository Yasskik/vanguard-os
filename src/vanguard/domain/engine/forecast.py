"""Annual three-statement forecast engine. Pure domain: Decimal only, no Qt/SQLite."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.engine.results import MetricStatus

FORECAST_MODEL_VERSION = "1.0.0"
BALANCE_TOLERANCE = Decimal("0.000001")

# Assumption keys (explicit 0 is allowed; missing is not zero)
KEY_GROWTH = "revenue_growth"
KEY_COGS_RATIO = "cogs_ratio"
KEY_OPEX_RATIO = "opex_ratio"
KEY_INTEREST_RATE = "interest_rate"
KEY_TAX_RATE = "tax_rate"
KEY_DSO_DAYS = "dso_days"
KEY_DIO_DAYS = "dio_days"
KEY_DPO_DAYS = "dpo_days"
KEY_DEP_RATE = "depreciation_rate"
KEY_CAPEX_RATIO = "capex_ratio"
KEY_DIVIDEND_PAYOUT = "dividend_payout"
KEY_DIVIDEND_AMOUNT = "dividend_amount"


@dataclass(frozen=True)
class Assumption:
    key: str
    value: Decimal | None  # None = missing (not zero)
    unit: str
    basis: str  # historical-derived | scenario | manual
    source_or_rationale: str
    author: str
    period: str = "*"  # "*" = all years, or a year label like "2026"


@dataclass(frozen=True)
class FinancingEvent:
    year: str
    kind: str  # draw | repayment | equity
    amount: Decimal
    rate: Decimal
    reason: str


@dataclass(frozen=True)
class BaseYearFacts:
    """Closing balances and flows of the reconciled historical base year."""

    year: str
    currency: str
    revenue: Decimal
    cogs: Decimal
    opex: Decimal
    ebit: Decimal
    interest: Decimal
    tax: Decimal
    net_income: Decimal
    cash: Decimal
    receivables: Decimal
    inventory: Decimal
    current_assets: Decimal
    noncurrent_assets: Decimal  # net fixed / NCA proxy
    total_assets: Decimal
    current_liabilities: Decimal  # payables proxy for demo
    noncurrent_debt: Decimal
    total_liabilities: Decimal
    equity: Decimal
    cfo: Decimal
    cfi: Decimal
    cff: Decimal
    depreciation: Decimal
    reconciled: bool
    revision_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class YearForecast:
    year: str
    revenue: Decimal | None
    cogs: Decimal | None
    opex: Decimal | None
    ebit: Decimal | None
    interest: Decimal | None
    ebt: Decimal | None
    tax: Decimal | None
    net_income: Decimal | None
    receivables: Decimal | None
    inventory: Decimal | None
    payables: Decimal | None
    depreciation: Decimal | None
    capex: Decimal | None
    net_fixed_assets: Decimal | None
    debt: Decimal | None
    dividends: Decimal | None
    equity: Decimal | None
    cash: Decimal | None
    current_assets: Decimal | None
    total_assets: Decimal | None
    total_liabilities: Decimal | None
    cfo: Decimal | None
    cfi: Decimal | None
    cff: Decimal | None
    delta_nwc: Decimal | None
    fcff: Decimal | None
    balance_ok: bool
    cash_shortfall: bool
    warnings: tuple[str, ...] = ()
    status: MetricStatus = MetricStatus.READY
    missing_keys: tuple[str, ...] = ()
    trace_inputs: tuple[tuple[str, Decimal], ...] = ()


@dataclass(frozen=True)
class ForecastResult:
    model_version: str
    base_year: str
    horizon: int
    currency: str
    status: MetricStatus
    years: tuple[YearForecast, ...]
    assumptions_used: tuple[Assumption, ...]
    financing_events: tuple[FinancingEvent, ...]
    historical_revision_ids: tuple[str, ...]
    input_hash: str
    warnings: tuple[str, ...] = ()
    formula_text: str = (
        "Revenue_t = Revenue_{t-1}*(1+g); "
        "EBIT = Rev-COGS-Opex; Tax = max(EBT,0)*tax_rate; "
        "Cash = Opening + CFO + CFI + CFF; no auto-financing plug"
    )


def _d(x: Decimal | int | str) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _get_assumption(
    assumptions: Mapping[str, Assumption],
    key: str,
    year: str,
) -> Assumption | None:
    year_key = f"{key}@{year}"
    if year_key in assumptions:
        return assumptions[year_key]
    if key in assumptions:
        return assumptions[key]
    return None


def _req(
    assumptions: Mapping[str, Assumption],
    key: str,
    year: str,
) -> tuple[Decimal | None, list[str]]:
    a = _get_assumption(assumptions, key, year)
    if a is None or a.value is None:
        return None, [key]
    return a.value, []


def suggest_historical_defaults(base: BaseYearFacts) -> list[Assumption]:
    """Historical-derived suggestions (not assumptions until accepted)."""
    out: list[Assumption] = []
    if base.revenue != 0:
        out.append(
            Assumption(
                KEY_COGS_RATIO,
                base.cogs / base.revenue,
                "fraction",
                "historical-derived",
                f"FY{base.year} COGS/Revenue",
                "system",
            )
        )
        out.append(
            Assumption(
                KEY_OPEX_RATIO,
                base.opex / base.revenue,
                "fraction",
                "historical-derived",
                f"FY{base.year} Opex/Revenue",
                "system",
            )
        )
        out.append(
            Assumption(
                KEY_DSO_DAYS,
                (base.receivables / base.revenue) * Decimal(365),
                "days",
                "historical-derived",
                f"FY{base.year} Receivables/Revenue * 365",
                "system",
            )
        )
        out.append(
            Assumption(
                KEY_CAPEX_RATIO,
                abs(base.cfi) / base.revenue if base.revenue else None,
                "fraction",
                "historical-derived",
                f"FY{base.year} |CFI|/Revenue (proxy)",
                "system",
            )
        )
    if base.cogs != 0:
        out.append(
            Assumption(
                KEY_DIO_DAYS,
                (base.inventory / base.cogs) * Decimal(365),
                "days",
                "historical-derived",
                f"FY{base.year} Inventory/COGS * 365",
                "system",
            )
        )
        out.append(
            Assumption(
                KEY_DPO_DAYS,
                (base.current_liabilities / base.cogs) * Decimal(365),
                "days",
                "historical-derived",
                f"FY{base.year} CurrentLiab/COGS * 365",
                "system",
            )
        )
    if base.noncurrent_assets != 0 and base.depreciation is not None:
        out.append(
            Assumption(
                KEY_DEP_RATE,
                base.depreciation / base.noncurrent_assets,
                "fraction",
                "historical-derived",
                f"FY{base.year} Depreciation/Opening NFA",
                "system",
            )
        )
    if base.ebit - base.interest > 0:
        ebt = base.ebit - base.interest
        out.append(
            Assumption(
                KEY_TAX_RATE,
                base.tax / ebt if ebt else None,
                "fraction",
                "historical-derived",
                f"FY{base.year} Tax/EBT",
                "system",
            )
        )
    if base.noncurrent_debt != 0:
        out.append(
            Assumption(
                KEY_INTEREST_RATE,
                base.interest / base.noncurrent_debt,
                "fraction",
                "historical-derived",
                f"FY{base.year} Interest/Debt",
                "system",
            )
        )
    out.append(
        Assumption(
            KEY_GROWTH,
            None,
            "fraction",
            "scenario",
            "Owner must set scenario growth",
            "system",
        )
    )
    out.append(
        Assumption(
            KEY_DIVIDEND_AMOUNT,
            Decimal(0),
            "currency",
            "manual",
            "Explicit 0 dividends unless set",
            "system",
        )
    )
    return out


def _hash_inputs(
    base: BaseYearFacts,
    assumptions: Mapping[str, Assumption],
    events: tuple[FinancingEvent, ...],
    horizon: int,
) -> str:
    payload = {
        "model": FORECAST_MODEL_VERSION,
        "base_year": base.year,
        "horizon": horizon,
        "revision_ids": list(base.revision_ids),
        "assumptions": {
            k: {
                "v": None if a.value is None else format(a.value, "f"),
                "u": a.unit,
                "b": a.basis,
                "s": a.source_or_rationale,
                "p": a.period,
            }
            for k, a in sorted(assumptions.items())
        },
        "events": [
            {
                "y": e.year,
                "k": e.kind,
                "a": format(e.amount, "f"),
                "r": format(e.rate, "f"),
            }
            for e in events
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _events_for_year(events: tuple[FinancingEvent, ...], year: str) -> list[FinancingEvent]:
    return [e for e in events if e.year == year]


def run_forecast(
    base: BaseYearFacts,
    assumptions_list: list[Assumption],
    financing_events: list[FinancingEvent] | None = None,
    *,
    horizon: int = 5,
) -> ForecastResult:
    """Project annual three-statement forecast for horizon years after base.year."""
    events = tuple(financing_events or ())
    # Index assumptions: year-specific overrides as key@year, else key
    amap: dict[str, Assumption] = {}
    for a in assumptions_list:
        if a.period and a.period != "*":
            amap[f"{a.key}@{a.period}"] = a
        else:
            amap[a.key] = a

    warnings: list[str] = []
    if not base.reconciled:
        warnings.append("Historical base year is not reconciled; forecast cannot be Ready.")

    years: list[YearForecast] = []
    prev_rev = base.revenue
    prev_cash = base.cash
    prev_rec = base.receivables
    prev_inv = base.inventory
    prev_pay = base.current_liabilities  # demo payables proxy
    prev_nfa = base.noncurrent_assets
    prev_debt = base.noncurrent_debt
    prev_equity = base.equity

    base_year_int = int(base.year)
    overall_status = MetricStatus.READY
    if not base.reconciled:
        overall_status = MetricStatus.BLOCKED

    for i in range(1, horizon + 1):
        year = str(base_year_int + i)
        missing: list[str] = []
        yw: list[str] = []

        growth, m = _req(amap, KEY_GROWTH, year)
        missing += m
        cogs_r, m = _req(amap, KEY_COGS_RATIO, year)
        missing += m
        opex_r, m = _req(amap, KEY_OPEX_RATIO, year)
        missing += m
        int_r, m = _req(amap, KEY_INTEREST_RATE, year)
        missing += m
        tax_r, m = _req(amap, KEY_TAX_RATE, year)
        missing += m
        dso, m = _req(amap, KEY_DSO_DAYS, year)
        missing += m
        dio, m = _req(amap, KEY_DIO_DAYS, year)
        missing += m
        dpo, m = _req(amap, KEY_DPO_DAYS, year)
        missing += m
        dep_r, m = _req(amap, KEY_DEP_RATE, year)
        missing += m
        capex_r, m = _req(amap, KEY_CAPEX_RATIO, year)
        missing += m

        # Dividends: explicit amount preferred; else payout * NI if positive
        div_amt_a = _get_assumption(amap, KEY_DIVIDEND_AMOUNT, year)
        div_pay_a = _get_assumption(amap, KEY_DIVIDEND_PAYOUT, year)

        if missing:
            years.append(
                YearForecast(
                    year=year,
                    revenue=None,
                    cogs=None,
                    opex=None,
                    ebit=None,
                    interest=None,
                    ebt=None,
                    tax=None,
                    net_income=None,
                    receivables=None,
                    inventory=None,
                    payables=None,
                    depreciation=None,
                    capex=None,
                    net_fixed_assets=None,
                    debt=None,
                    dividends=None,
                    equity=None,
                    cash=None,
                    current_assets=None,
                    total_assets=None,
                    total_liabilities=None,
                    cfo=None,
                    cfi=None,
                    cff=None,
                    delta_nwc=None,
                    fcff=None,
                    balance_ok=False,
                    cash_shortfall=False,
                    warnings=(f"Missing assumptions: {', '.join(sorted(set(missing)))}",),
                    status=MetricStatus.BLOCKED,
                    missing_keys=tuple(sorted(set(missing))),
                )
            )
            overall_status = MetricStatus.BLOCKED
            continue

        assert growth is not None and cogs_r is not None and opex_r is not None
        assert int_r is not None and tax_r is not None
        assert dso is not None and dio is not None and dpo is not None
        assert dep_r is not None and capex_r is not None

        if growth > Decimal("0.5"):
            yw.append(f"Growth {growth} exceeds 50% diagnostic threshold.")
        if cogs_r < 0 or cogs_r > 1 or opex_r < 0 or opex_r > 1:
            yw.append("Margin driver outside 0–100%.")

        revenue = prev_rev * (Decimal(1) + growth)
        cogs = revenue * cogs_r
        opex = revenue * opex_r
        ebit = revenue - cogs - opex
        interest = prev_debt * int_r
        ebt = ebit - interest
        # Tax: 0 when PBT <= 0 unless assumed otherwise (no auto tax benefit)
        if ebt <= 0:
            tax = Decimal(0)
            yw.append("EBT ≤ 0: tax set to 0 (no automatic tax benefit).")
        else:
            tax = ebt * tax_r
        net_income = ebt - tax

        receivables = revenue * dso / Decimal(365)
        inventory = cogs * dio / Decimal(365)
        payables = cogs * dpo / Decimal(365)
        depreciation = prev_nfa * dep_r
        capex = revenue * capex_r
        nfa = prev_nfa + capex - depreciation

        ye = _events_for_year(events, year)
        draws = sum((e.amount for e in ye if e.kind == "draw"), Decimal(0))
        repay = sum((e.amount for e in ye if e.kind == "repayment"), Decimal(0))
        equity_iss = sum((e.amount for e in ye if e.kind == "equity"), Decimal(0))
        debt = prev_debt + draws - repay
        if debt < 0:
            yw.append("Debt would fall below zero after repayments.")
            years.append(
                YearForecast(
                    year=year,
                    revenue=revenue,
                    cogs=cogs,
                    opex=opex,
                    ebit=ebit,
                    interest=interest,
                    ebt=ebt,
                    tax=tax,
                    net_income=net_income,
                    receivables=receivables,
                    inventory=inventory,
                    payables=payables,
                    depreciation=depreciation,
                    capex=capex,
                    net_fixed_assets=nfa,
                    debt=debt,
                    dividends=None,
                    equity=None,
                    cash=None,
                    current_assets=None,
                    total_assets=None,
                    total_liabilities=None,
                    cfo=None,
                    cfi=None,
                    cff=None,
                    delta_nwc=None,
                    fcff=None,
                    balance_ok=False,
                    cash_shortfall=False,
                    warnings=tuple(yw),
                    status=MetricStatus.BLOCKED,
                )
            )
            overall_status = MetricStatus.BLOCKED
            continue

        # Dividends
        if div_amt_a is not None and div_amt_a.value is not None:
            dividends = div_amt_a.value
        elif div_pay_a is not None and div_pay_a.value is not None and net_income > 0:
            dividends = net_income * div_pay_a.value
        elif div_amt_a is None and div_pay_a is None:
            # Missing dividend assumption → treat as explicit need; block
            missing.append(KEY_DIVIDEND_AMOUNT)
            years.append(
                YearForecast(
                    year=year,
                    revenue=revenue,
                    cogs=cogs,
                    opex=opex,
                    ebit=ebit,
                    interest=interest,
                    ebt=ebt,
                    tax=tax,
                    net_income=net_income,
                    receivables=receivables,
                    inventory=inventory,
                    payables=payables,
                    depreciation=depreciation,
                    capex=capex,
                    net_fixed_assets=nfa,
                    debt=debt,
                    dividends=None,
                    equity=None,
                    cash=None,
                    current_assets=None,
                    total_assets=None,
                    total_liabilities=None,
                    cfo=None,
                    cfi=None,
                    cff=None,
                    delta_nwc=None,
                    fcff=None,
                    balance_ok=False,
                    cash_shortfall=False,
                    warnings=("Missing dividend assumption (use explicit 0 if none).",),
                    status=MetricStatus.BLOCKED,
                    missing_keys=(KEY_DIVIDEND_AMOUNT,),
                )
            )
            overall_status = MetricStatus.BLOCKED
            continue
        else:
            dividends = Decimal(0)

        equity = prev_equity + net_income - dividends + equity_iss

        delta_rec = receivables - prev_rec
        delta_inv = inventory - prev_inv
        delta_pay = payables - prev_pay
        delta_nwc = delta_rec + delta_inv - delta_pay

        cfo = net_income + depreciation - delta_rec - delta_inv + delta_pay
        cfi = -capex
        cff = draws - repay - dividends + equity_iss
        cash = prev_cash + cfo + cfi + cff
        cash_shortfall = cash < 0
        if cash_shortfall:
            yw.append(f"Cash shortfall {cash}; no automatic financing was added.")

        current_assets = cash + receivables + inventory
        total_assets = current_assets + nfa
        total_liabilities = payables + debt
        # Check: assets = liabilities + equity
        imbalance = total_assets - total_liabilities - equity
        balance_ok = abs(imbalance) <= BALANCE_TOLERANCE
        if not balance_ok:
            yw.append(f"Balance sheet imbalance {imbalance}.")

        # FCFF = EBIT*(1-tax_rate) + D&A - capex - ΔONWC
        # Use statutory tax rate on EBIT (standard FCFF), not actual tax paid
        fcff = ebit * (Decimal(1) - tax_r) + depreciation - capex - delta_nwc

        ystatus = MetricStatus.READY
        if not base.reconciled or not balance_ok:
            ystatus = MetricStatus.BLOCKED
        elif cash_shortfall or yw:
            ystatus = MetricStatus.QUALIFIED

        if ystatus is MetricStatus.BLOCKED:
            overall_status = MetricStatus.BLOCKED
        elif ystatus is MetricStatus.QUALIFIED and overall_status is MetricStatus.READY:
            overall_status = MetricStatus.QUALIFIED

        years.append(
            YearForecast(
                year=year,
                revenue=revenue,
                cogs=cogs,
                opex=opex,
                ebit=ebit,
                interest=interest,
                ebt=ebt,
                tax=tax,
                net_income=net_income,
                receivables=receivables,
                inventory=inventory,
                payables=payables,
                depreciation=depreciation,
                capex=capex,
                net_fixed_assets=nfa,
                debt=debt,
                dividends=dividends,
                equity=equity,
                cash=cash,
                current_assets=current_assets,
                total_assets=total_assets,
                total_liabilities=total_liabilities,
                cfo=cfo,
                cfi=cfi,
                cff=cff,
                delta_nwc=delta_nwc,
                fcff=fcff,
                balance_ok=balance_ok,
                cash_shortfall=cash_shortfall,
                warnings=tuple(yw),
                status=ystatus,
                trace_inputs=(
                    ("opening_revenue", prev_rev),
                    ("opening_cash", prev_cash),
                    ("opening_receivables", prev_rec),
                    ("opening_inventory", prev_inv),
                    ("opening_payables", prev_pay),
                    ("opening_fixed_assets", prev_nfa),
                    ("opening_debt", prev_debt),
                    ("opening_equity", prev_equity),
                    ("growth", growth),
                    ("cogs_rate", cogs_r),
                    ("opex_rate", opex_r),
                    ("interest_rate", int_r),
                    ("tax_rate", tax_r),
                    ("dso", dso),
                    ("dio", dio),
                    ("dpo", dpo),
                    ("depreciation_rate", dep_r),
                    ("capex_rate", capex_r),
                    ("draws", draws),
                    ("repayments", repay),
                    ("equity_issuance", equity_iss),
                    ("delta_receivables", delta_rec),
                    ("delta_inventory", delta_inv),
                    ("delta_payables", delta_pay),
                    ("days", Decimal(365)),
                    ("imbalance", imbalance),
                ),
            )
        )

        prev_rev = revenue
        prev_cash = cash
        prev_rec = receivables
        prev_inv = inventory
        prev_pay = payables
        prev_nfa = nfa
        prev_debt = debt
        prev_equity = equity

    ih = _hash_inputs(base, amap, events, horizon)
    return ForecastResult(
        model_version=FORECAST_MODEL_VERSION,
        base_year=base.year,
        horizon=horizon,
        currency=base.currency,
        status=overall_status,
        years=tuple(years),
        assumptions_used=tuple(assumptions_list),
        financing_events=events,
        historical_revision_ids=base.revision_ids,
        input_hash=ih,
        warnings=tuple(warnings),
    )
