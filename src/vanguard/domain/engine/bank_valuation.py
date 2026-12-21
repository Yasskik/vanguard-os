"""Bank equity valuation: DDM, residual income, P/B, P/E. Pure domain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from vanguard.domain.engine.results import MetricStatus

BANK_VALUATION_MODEL_VERSION = "1.0.0"
PRICE_STALE_DAYS = 90
FCFF_BLOCK_REASON = "Corporate FCFF/DCF is not eligible for banks by default (mandate section 15)"


@dataclass(frozen=True)
class CostOfEquity:
    rate: Decimal | None
    source: str
    currency: str
    basis: str  # nominal | real
    as_of: str


@dataclass(frozen=True)
class DividendForecast:
    year: str
    dps: Decimal | None


@dataclass(frozen=True)
class RiPeriodInput:
    year: str
    net_income: Decimal | None
    dividends: Decimal | None
    other_equity_change: Decimal | None = None  # OCI etc.
    other_equity_note: str = ""


@dataclass(frozen=True)
class BankPriceRef:
    price: Decimal | None
    as_of: str
    currency: str
    source: str


@dataclass(frozen=True)
class BankShareCount:
    shares: Decimal | None
    as_of: str
    source: str


@dataclass(frozen=True)
class DdmResult:
    status: MetricStatus
    value_per_share: Decimal | None
    formula_text: str
    ke: Decimal | None
    g: Decimal | None
    stages: tuple[tuple[str, Decimal | None, Decimal | None], ...]  # year, dps, pv
    terminal_pv: Decimal | None
    warnings: tuple[str, ...] = ()
    label: str = "cost of equity (Ke)"


@dataclass(frozen=True)
class RiResult:
    status: MetricStatus
    value: Decimal | None
    formula_text: str
    ke: Decimal | None
    opening_book: Decimal | None
    periods: tuple[
        tuple[str, Decimal | None, Decimal | None, Decimal | None, Decimal | None], ...
    ]  # year, NI, div, closing book, RI, (pv stored in warnings/stages)
    pv_ri: tuple[tuple[str, Decimal | None], ...]
    terminal_pv: Decimal | None
    clean_surplus_exceptions: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    label: str = "cost of equity (Ke)"


@dataclass(frozen=True)
class MultipleResult:
    metric: str  # PB | PE
    value: Decimal | None
    status: MetricStatus
    formula_text: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class BankValuationBundle:
    method: str
    status: MetricStatus
    currency: str
    ddm: DdmResult | None
    ri: RiResult | None
    pb: MultipleResult | None
    pe: MultipleResult | None
    fcff_eligible: bool
    fcff_block_reason: str
    override_reason: str
    ke_label: str
    input_hash: str
    model_version: str = BANK_VALUATION_MODEL_VERSION
    warnings: tuple[str, ...] = ()


def corporate_fcff_eligible_for_bank(
    *,
    override_reason: str = "",
) -> tuple[bool, str, MetricStatus]:
    """Banks: FCFF blocked by default. Educational override only with recorded reason."""
    if override_reason.strip():
        return (
            True,
            "Educational / Qualified — corporate method applied to a bank",
            MetricStatus.QUALIFIED,
        )
    return False, FCFF_BLOCK_REASON, MetricStatus.BLOCKED


def compute_ddm_constant(
    dps1: Decimal | None,
    ke: Decimal | None,
    g: Decimal | None,
) -> DdmResult:
    """G018: value = DPS_1 / (Ke − g)."""
    if dps1 is None or ke is None or g is None:
        return DdmResult(
            status=MetricStatus.NA,
            value_per_share=None,
            formula_text="DPS_1 / (Ke - g)",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=("Missing DPS, Ke or g → DDM N/A",),
        )
    if ke <= Decimal(-1):
        return DdmResult(
            status=MetricStatus.BLOCKED,
            value_per_share=None,
            formula_text="DPS_1 / (Ke - g)",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=("Ke ≤ -1 → DDM Blocked",),
        )
    if ke <= g:
        return DdmResult(
            status=MetricStatus.BLOCKED,
            value_per_share=None,
            formula_text="DPS_1 / (Ke - g)",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=("Ke ≤ g → DDM Blocked (Gordon terminal requires Ke > g)",),
        )
    value = dps1 / (ke - g)
    return DdmResult(
        status=MetricStatus.READY,
        value_per_share=value,
        formula_text="DPS_1 / (Ke - g)",
        ke=ke,
        g=g,
        stages=(("1", dps1, value),),
        terminal_pv=value,
    )


def compute_ddm_multistage(
    dividends: tuple[DividendForecast, ...],
    ke: Decimal | None,
    g: Decimal | None,
) -> DdmResult:
    """Multi-stage DDM with Gordon terminal on last DPS if Ke > g."""
    if ke is None or g is None:
        return DdmResult(
            status=MetricStatus.NA,
            value_per_share=None,
            formula_text="Σ DPS_t/(1+Ke)^t + TV/(1+Ke)^n",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=("Missing Ke or g → DDM N/A",),
        )
    if ke <= g:
        return DdmResult(
            status=MetricStatus.BLOCKED,
            value_per_share=None,
            formula_text="Σ DPS_t/(1+Ke)^t + TV/(1+Ke)^n",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=("Ke ≤ g → DDM Blocked",),
        )
    if not dividends or any(d.dps is None for d in dividends):
        return DdmResult(
            status=MetricStatus.NA,
            value_per_share=None,
            formula_text="Σ DPS_t/(1+Ke)^t + TV/(1+Ke)^n",
            ke=ke,
            g=g,
            stages=(),
            terminal_pv=None,
            warnings=(
                "No dividend history or incomplete forecast — payments are never invented; "
                + "consider residual income or P/B",
            ),
        )

    stages: list[tuple[str, Decimal | None, Decimal | None]] = []
    total = Decimal(0)
    for i, d in enumerate(dividends, start=1):
        assert d.dps is not None
        pv = d.dps / ((Decimal(1) + ke) ** i)
        stages.append((d.year, d.dps, pv))
        total += pv

    last = dividends[-1].dps
    assert last is not None
    n = len(dividends)
    tv = last * (Decimal(1) + g) / (ke - g)
    tv_pv = tv / ((Decimal(1) + ke) ** n)
    total += tv_pv

    return DdmResult(
        status=MetricStatus.READY,
        value_per_share=total,
        formula_text="Σ DPS_t/(1+Ke)^t + [DPS_n*(1+g)/(Ke-g)]/(1+Ke)^n",
        ke=ke,
        g=g,
        stages=tuple(stages),
        terminal_pv=tv_pv,
    )


def compute_residual_income(
    opening_book: Decimal | None,
    periods: tuple[RiPeriodInput, ...],
    ke: Decimal | None,
    *,
    terminal_ri: Decimal | None,
    terminal_assumption: str,
) -> RiResult:
    """G019-style RI with explicit terminal RI assumption."""
    warnings: list[str] = []
    exceptions: list[str] = []

    if ke is None:
        return RiResult(
            status=MetricStatus.NA,
            value=None,
            formula_text="B0 + Σ RI_t/(1+Ke)^t + TV_RI",
            ke=ke,
            opening_book=opening_book,
            periods=(),
            pv_ri=(),
            terminal_pv=None,
            warnings=("Missing cost of equity (Ke) → RI N/A",),
        )
    if opening_book is None:
        return RiResult(
            status=MetricStatus.NA,
            value=None,
            formula_text="B0 + Σ RI_t/(1+Ke)^t + TV_RI",
            ke=ke,
            opening_book=None,
            periods=(),
            pv_ri=(),
            terminal_pv=None,
            warnings=("Missing opening book equity → RI N/A",),
        )
    if opening_book <= 0:
        warnings.append("Negative or zero beginning book equity — shown; RI may be Qualified")
    if terminal_ri is None or not terminal_assumption.strip():
        return RiResult(
            status=MetricStatus.BLOCKED,
            value=None,
            formula_text="B0 + Σ RI_t/(1+Ke)^t + TV_RI",
            ke=ke,
            opening_book=opening_book,
            periods=(),
            pv_ri=(),
            terminal_pv=None,
            warnings=("Terminal RI requires an explicit fade or zero-RI assumption",),
        )

    book = opening_book
    period_rows: list[
        tuple[str, Decimal | None, Decimal | None, Decimal | None, Decimal | None]
    ] = []
    pv_rows: list[tuple[str, Decimal | None]] = []
    total_pv = Decimal(0)

    for i, p in enumerate(periods, start=1):
        if p.net_income is None or p.dividends is None:
            return RiResult(
                status=MetricStatus.NA,
                value=None,
                formula_text="B0 + Σ RI_t/(1+Ke)^t + TV_RI",
                ke=ke,
                opening_book=opening_book,
                periods=tuple(period_rows),
                pv_ri=tuple(pv_rows),
                terminal_pv=None,
                warnings=("Incomplete NI or dividends in a period → RI N/A",),
            )
        beginning = book
        ri = p.net_income - ke * beginning
        other = p.other_equity_change or Decimal(0)
        if p.other_equity_change is not None and p.other_equity_change != 0:
            note = p.other_equity_note or "OCI or direct equity change"
            exceptions.append(f"{p.year}: {note} = {p.other_equity_change}")
        closing = beginning + p.net_income - p.dividends + other
        period_rows.append((p.year, p.net_income, p.dividends, closing, ri))
        pv = ri / ((Decimal(1) + ke) ** i)
        pv_rows.append((p.year, pv))
        total_pv += pv
        book = closing

    n = len(periods)
    terminal_pv = terminal_ri / ((Decimal(1) + ke) ** n) if n else terminal_ri
    value = opening_book + total_pv + (terminal_pv or Decimal(0))

    status = MetricStatus.READY
    if exceptions:
        status = MetricStatus.QUALIFIED
        warnings.append("Clean-surplus exceptions listed — result Qualified")
    if opening_book <= 0:
        status = MetricStatus.QUALIFIED

    return RiResult(
        status=status,
        value=value,
        formula_text="B0 + Σ RI_t/(1+Ke)^t + TV_RI",
        ke=ke,
        opening_book=opening_book,
        periods=tuple(period_rows),
        pv_ri=tuple(pv_rows),
        terminal_pv=terminal_pv,
        clean_surplus_exceptions=tuple(exceptions),
        warnings=tuple(warnings),
    )


def compute_pb(
    price: Decimal | None,
    book_per_share: Decimal | None,
    *,
    aligned: bool,
    alignment_note: str = "",
) -> MultipleResult:
    if not aligned:
        return MultipleResult(
            metric="PB",
            value=None,
            status=MetricStatus.BLOCKED,
            formula_text="price / book_value_per_common_share",
            warnings=(
                f"P/B not comparable: {alignment_note or 'period/share class/currency/definition mismatch'}",
            ),
        )
    if price is None or book_per_share is None:
        return MultipleResult(
            metric="PB",
            value=None,
            status=MetricStatus.NA,
            formula_text="price / book_value_per_common_share",
            warnings=("Missing price or book per share → P/B N/A",),
        )
    if book_per_share == 0:
        return MultipleResult(
            metric="PB",
            value=None,
            status=MetricStatus.NA,
            formula_text="price / book_value_per_common_share",
            warnings=("Book per share is zero → P/B N/A",),
        )
    return MultipleResult(
        metric="PB",
        value=price / book_per_share,
        status=MetricStatus.READY,
        formula_text="price / book_value_per_common_share",
        warnings=("Low P/B is never described as cheap — read with asset quality and capital.",),
    )


def compute_pe(
    price: Decimal | None,
    eps: Decimal | None,
    *,
    aligned: bool,
    alignment_note: str = "",
) -> MultipleResult:
    if not aligned:
        return MultipleResult(
            metric="PE",
            value=None,
            status=MetricStatus.BLOCKED,
            formula_text="price / earnings_per_common_share",
            warnings=(
                f"P/E not comparable: {alignment_note or 'period/share class/currency/definition mismatch'}",
            ),
        )
    if price is None or eps is None:
        return MultipleResult(
            metric="PE",
            value=None,
            status=MetricStatus.NA,
            formula_text="price / earnings_per_common_share",
            warnings=("Missing price or EPS → P/E N/A",),
        )
    if eps <= 0:
        return MultipleResult(
            metric="PE",
            value=None,
            status=MetricStatus.NA,
            formula_text="price / earnings_per_common_share",
            warnings=("Negative or zero earnings → P/E N/A",),
        )
    return MultipleResult(
        metric="PE",
        value=price / eps,
        status=MetricStatus.READY,
        formula_text="price / earnings_per_common_share",
    )


def price_status(price: BankPriceRef | None, valuation_date: str) -> tuple[MetricStatus, str]:
    if price is None or price.price is None or not price.as_of:
        return MetricStatus.NA, "Missing dated price → N/A"
    try:
        as_of = date.fromisoformat(price.as_of)
        val_d = date.fromisoformat(valuation_date)
    except ValueError:
        return MetricStatus.QUALIFIED, "Unparseable price or valuation date"
    if as_of < val_d - timedelta(days=PRICE_STALE_DAYS):
        return (
            MetricStatus.QUALIFIED,
            f"Price older than {PRICE_STALE_DAYS} days before valuation date",
        )
    return MetricStatus.READY, ""


def run_bank_valuation(
    *,
    method: str,
    ke: CostOfEquity,
    currency: str,
    dps1: Decimal | None = None,
    g: Decimal | None = None,
    dividends: tuple[DividendForecast, ...] = (),
    opening_book: Decimal | None = None,
    ri_periods: tuple[RiPeriodInput, ...] = (),
    terminal_ri: Decimal | None = None,
    terminal_assumption: str = "",
    price: BankPriceRef | None = None,
    book_per_share: Decimal | None = None,
    eps: Decimal | None = None,
    multiples_aligned: bool = False,
    alignment_note: str = "",
    valuation_date: str = "",
    fcff_override_reason: str = "",
) -> BankValuationBundle:
    fcff_ok, fcff_reason, _ = corporate_fcff_eligible_for_bank(override_reason=fcff_override_reason)
    warnings: list[str] = []
    if ke.rate is None or not ke.source.strip():
        warnings.append("Cost of equity (Ke) must be entered with a source")

    ddm: DdmResult | None = None
    ri: RiResult | None = None
    pb: MultipleResult | None = None
    pe: MultipleResult | None = None

    m = method.strip().upper()
    if m in {"DDM", "DDM_CONSTANT", "ALL"}:
        if dividends:
            ddm = compute_ddm_multistage(dividends, ke.rate, g)
        else:
            ddm = compute_ddm_constant(dps1, ke.rate, g)
    if m in {"RI", "RESIDUAL", "RESIDUAL_INCOME", "ALL"}:
        ri = compute_residual_income(
            opening_book,
            ri_periods,
            ke.rate,
            terminal_ri=terminal_ri,
            terminal_assumption=terminal_assumption,
        )
    if m in {"PB", "P/B", "ALL"}:
        pb = compute_pb(
            price.price if price else None,
            book_per_share,
            aligned=multiples_aligned,
            alignment_note=alignment_note,
        )
    if m in {"PE", "P/E", "ALL"}:
        pe = compute_pe(
            price.price if price else None,
            eps,
            aligned=multiples_aligned,
            alignment_note=alignment_note,
        )

    if price is not None and valuation_date:
        pst, pmsg = price_status(price, valuation_date)
        if pst is not MetricStatus.READY and pmsg:
            warnings.append(pmsg)

    statuses = [x.status for x in (ddm, ri, pb, pe) if x is not None]
    if not statuses:
        status = MetricStatus.NA
    elif any(s is MetricStatus.BLOCKED for s in statuses) and all(
        s in {MetricStatus.BLOCKED, MetricStatus.NA} for s in statuses
    ):
        status = MetricStatus.BLOCKED
    elif any(s is MetricStatus.READY for s in statuses):
        status = (
            MetricStatus.QUALIFIED
            if any(s is MetricStatus.QUALIFIED for s in statuses) or warnings
            else MetricStatus.READY
        )
    else:
        status = statuses[0]

    payload = {
        "method": m,
        "ke": str(ke.rate),
        "g": str(g),
        "dps1": str(dps1),
        "opening_book": str(opening_book),
        "terminal_ri": str(terminal_ri),
        "model": BANK_VALUATION_MODEL_VERSION,
    }
    input_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    return BankValuationBundle(
        method=m,
        status=status,
        currency=currency,
        ddm=ddm,
        ri=ri,
        pb=pb,
        pe=pe,
        fcff_eligible=fcff_ok,
        fcff_block_reason=fcff_reason,
        override_reason=fcff_override_reason,
        ke_label="cost of equity (Ke)",
        input_hash=input_hash,
        warnings=tuple(warnings),
    )
