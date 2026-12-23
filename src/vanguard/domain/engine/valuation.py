"""Corporate FCFF / DCF valuation, equity bridge, sensitivity. Pure domain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from vanguard.domain.engine.forecast import FORECAST_MODEL_VERSION, ForecastResult
from vanguard.domain.engine.results import MetricStatus

VALUATION_MODEL_VERSION = "1.0.0"
PRICE_STALE_DAYS = 90


@dataclass(frozen=True)
class WaccInput:
    rate: Decimal | None
    source: str
    currency: str
    basis: str  # nominal | real
    as_of: str  # ISO date


@dataclass(frozen=True)
class BridgeItem:
    key: str  # excess_cash | other_nonop_assets | debt | minority | other_claims
    label: str
    amount: Decimal | None
    source: str
    as_of: str
    source_fact_id: str | None = None


@dataclass(frozen=True)
class ShareCount:
    shares: Decimal | None
    as_of: str
    source: str


@dataclass(frozen=True)
class PriceRef:
    price: Decimal | None
    as_of: str
    currency: str
    source: str


@dataclass(frozen=True)
class PeerMultiple:
    peer_name: str
    metric: str  # PE | EV_EBITDA | EV_REVENUE
    value: Decimal | None
    as_of: str
    currency: str
    inclusion_reason: str
    earnings: Decimal | None = None  # for PE sign check


@dataclass(frozen=True)
class FcffResult:
    value: Decimal | None
    status: MetricStatus
    formula_text: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class TerminalResult:
    method: str  # gordon | exit_multiple
    value: Decimal | None
    status: MetricStatus
    formula_text: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class DcfResult:
    status: MetricStatus
    currency: str
    wacc: Decimal | None
    growth: Decimal | None
    fcff_by_year: tuple[tuple[str, Decimal | None], ...]
    pv_fcff_by_year: tuple[tuple[str, Decimal | None], ...]
    gordon_tv: TerminalResult | None
    exit_tv: TerminalResult | None
    tv_used: Decimal | None
    tv_method_used: str
    pv_tv: Decimal | None
    enterprise_value: Decimal | None
    equity_value: Decimal | None
    value_per_share: Decimal | None
    bridge_items: tuple[BridgeItem, ...]
    shares: ShareCount
    price: PriceRef | None
    price_comparison: Decimal | None  # (vps - price) / price if both Ready
    price_status: MetricStatus
    peer_multiples: tuple[PeerMultiple, ...]
    peer_implied: tuple[tuple[str, Decimal | None, MetricStatus], ...]
    input_hash: str
    model_version: str
    forecast_hash: str
    warnings: tuple[str, ...] = ()
    formula_text: str = (
        "FCFF = EBIT*(1-t)+D&A-capex-dNWC; "
        "TV_gordon = FCFF_n*(1+g)/(WACC-g) iff WACC>g; "
        "EV = sum PV(FCFF)+PV(TV); Equity = EV + nonop - claims"
    )


@dataclass(frozen=True)
class HeatmapCell:
    wacc: Decimal
    growth: Decimal
    value: Decimal | None
    status: MetricStatus  # READY or NA
    calculation: DcfResult | None = None


@dataclass(frozen=True)
class SensitivityHeatmap:
    rows_wacc: tuple[Decimal, ...]
    cols_growth: tuple[Decimal, ...]
    cells: tuple[HeatmapCell, ...]  # row-major
    output: str  # value_per_share | enterprise_value


def compute_fcff(
    ebit: Decimal,
    tax_fraction: Decimal,
    da: Decimal,
    capex: Decimal,
    delta_operating_nwc: Decimal,
) -> FcffResult:
    """G008: FCFF = EBIT*(1-t) + D&A - capex - dNWC."""
    value = ebit * (Decimal(1) - tax_fraction) + da - capex - delta_operating_nwc
    return FcffResult(
        value=value,
        status=MetricStatus.READY,
        formula_text="EBIT*(1-tax_fraction)+DA-capex-delta_operating_nwc",
    )


def compute_gordon_terminal(
    last_fcff: Decimal,
    wacc: Decimal,
    g: Decimal,
) -> TerminalResult:
    """G009 Ready when WACC > g; G010 Blocked when WACC <= g."""
    if wacc <= g:
        return TerminalResult(
            method="gordon",
            value=None,
            status=MetricStatus.BLOCKED,
            formula_text="FCFF_n*(1+g)/(WACC-g)",
            warnings=("WACC must exceed perpetual growth (G010).",),
        )
    value = last_fcff * (Decimal(1) + g) / (wacc - g)
    return TerminalResult(
        method="gordon",
        value=value,
        status=MetricStatus.READY,
        formula_text="FCFF_n*(1+g)/(WACC-g)",
    )


def compute_exit_multiple_terminal(
    terminal_ebitda: Decimal | None,
    multiple: Decimal | None,
) -> TerminalResult:
    if terminal_ebitda is None or multiple is None:
        return TerminalResult(
            method="exit_multiple",
            value=None,
            status=MetricStatus.NA,
            formula_text="EBITDA_n * exit_multiple",
            warnings=("Exit multiple or terminal EBITDA missing.",),
        )
    return TerminalResult(
        method="exit_multiple",
        value=terminal_ebitda * multiple,
        status=MetricStatus.READY,
        formula_text="EBITDA_n * exit_multiple",
    )


def compute_dcf_ev(
    fcff_year_end: list[Decimal],
    wacc: Decimal,
    g: Decimal,
) -> tuple[MetricStatus, Decimal | None, Decimal | None, list[Decimal], str]:
    """G011: discount year-end FCFF + Gordon TV at end of year n."""
    if not fcff_year_end:
        return MetricStatus.BLOCKED, None, None, [], "No FCFF series"
    tv = compute_gordon_terminal(fcff_year_end[-1], wacc, g)
    if tv.status is not MetricStatus.READY or tv.value is None:
        return MetricStatus.BLOCKED, None, None, [], tv.warnings[0] if tv.warnings else "TV blocked"
    pvs: list[Decimal] = []
    total = Decimal(0)
    n = len(fcff_year_end)
    for t, fcff in enumerate(fcff_year_end, start=1):
        df = (Decimal(1) + wacc) ** t
        pv = fcff / df
        pvs.append(pv)
        total += pv
    pv_tv = tv.value / ((Decimal(1) + wacc) ** n)
    total += pv_tv
    return MetricStatus.READY, total, pv_tv, pvs, ""


def _bridge_equity(
    ev: Decimal,
    items: list[BridgeItem],
    shares: ShareCount,
) -> tuple[MetricStatus, Decimal | None, Decimal | None, list[str]]:
    warnings: list[str] = []
    # Double-count: same source_fact_id on two lines
    seen: dict[str, str] = {}
    for it in items:
        if it.source_fact_id:
            if it.source_fact_id in seen:
                return (
                    MetricStatus.BLOCKED,
                    None,
                    None,
                    [
                        (
                            f"Double-count blocked: fact {it.source_fact_id} "
                            f"on {seen[it.source_fact_id]} and {it.key}."
                        )
                    ],
                )
            seen[it.source_fact_id] = it.key

    equity = ev
    for it in items:
        if it.amount is None:
            return (
                MetricStatus.BLOCKED,
                None,
                None,
                [f"Bridge item {it.key} is missing (not zero)."],
            )
        if it.key in {"excess_cash", "other_nonop_assets"}:
            equity += it.amount
        else:
            equity -= it.amount

    if shares.shares is None:
        return MetricStatus.BLOCKED, equity, None, ["Share count is missing."]
    if shares.shares <= 0:
        return MetricStatus.BLOCKED, equity, None, ["Share count must be positive."]
    vps = equity / shares.shares
    return MetricStatus.READY, equity, vps, warnings


def _price_status(price: PriceRef | None, valuation_date: date) -> MetricStatus:
    if price is None or price.price is None or not price.as_of:
        return MetricStatus.NA
    try:
        as_of = date.fromisoformat(price.as_of[:10])
    except ValueError:
        return MetricStatus.QUALIFIED
    if as_of < valuation_date - timedelta(days=PRICE_STALE_DAYS):
        return MetricStatus.QUALIFIED
    return MetricStatus.READY


def run_valuation(
    forecast: ForecastResult,
    *,
    wacc: WaccInput,
    growth: Decimal | None,
    terminal_method: str = "gordon",  # gordon | exit_multiple | both
    exit_multiple: Decimal | None = None,
    normalize_terminal: bool = False,
    bridge_items: list[BridgeItem] | None = None,
    shares: ShareCount,
    price: PriceRef | None = None,
    peer_multiples: list[PeerMultiple] | None = None,
    valuation_date: date | None = None,
) -> DcfResult:
    """Full corporate DCF from a ForecastResult + owner WACC and bridge."""
    warnings: list[str] = []
    vdate = valuation_date or date.today()
    items = list(bridge_items or [])
    peers = list(peer_multiples or [])

    if forecast.status is MetricStatus.BLOCKED:
        warnings.append("Forecast is Blocked; valuation cannot be Ready.")

    if wacc.rate is None or not wacc.source:
        return _blocked(
            forecast,
            wacc,
            growth,
            items,
            shares,
            price,
            peers,
            warnings + ["WACC rate and source are required (never computed)."],
        )
    if growth is None:
        return _blocked(
            forecast,
            wacc,
            growth,
            items,
            shares,
            price,
            peers,
            warnings + ["Terminal growth is missing."],
        )
    if wacc.currency and forecast.currency and wacc.currency != forecast.currency:
        return _blocked(
            forecast,
            wacc,
            growth,
            items,
            shares,
            price,
            peers,
            warnings + ["WACC currency does not match forecast cash-flow currency."],
        )

    fcff_pairs: list[tuple[str, Decimal | None]] = []
    fcff_vals: list[Decimal] = []
    for y in forecast.years:
        fcff_pairs.append((y.year, y.fcff))
        if y.fcff is None:
            return _blocked(
                forecast,
                wacc,
                growth,
                items,
                shares,
                price,
                peers,
                warnings + [f"FCFF missing for {y.year}."],
            )
        fcff_vals.append(y.fcff)

    last_year = forecast.years[-1] if forecast.years else None
    last_fcff = fcff_vals[-1]

    # Optional terminal FCFF normalization (capex ~= dep + g*NFA proxy note)
    if normalize_terminal and last_year and last_year.depreciation is not None:
        # Keep last FCFF but record the choice; user-facing note only for v1
        warnings.append("Terminal FCFF normalization option recorded (capex≈dep+g).")

    gordon = compute_gordon_terminal(last_fcff, wacc.rate, growth)
    ebitda_n = None
    if last_year and last_year.ebit is not None and last_year.depreciation is not None:
        ebitda_n = last_year.ebit + last_year.depreciation
    exit_tv = compute_exit_multiple_terminal(ebitda_n, exit_multiple)

    # Choose TV for EV
    tv_used: Decimal | None = None
    tv_method = terminal_method
    if terminal_method == "gordon":
        if gordon.status is not MetricStatus.READY:
            return _blocked(
                forecast,
                wacc,
                growth,
                items,
                shares,
                price,
                peers,
                warnings + list(gordon.warnings),
                gordon=gordon,
                exit_tv=exit_tv,
            )
        tv_used = gordon.value
        tv_method = "gordon"
    elif terminal_method == "exit_multiple":
        if exit_tv.status is not MetricStatus.READY:
            return _blocked(
                forecast,
                wacc,
                growth,
                items,
                shares,
                price,
                peers,
                warnings + list(exit_tv.warnings),
                gordon=gordon,
                exit_tv=exit_tv,
            )
        tv_used = exit_tv.value
        tv_method = "exit_multiple"
    else:  # both: use Gordon for EV, show exit beside
        if gordon.status is not MetricStatus.READY:
            return _blocked(
                forecast,
                wacc,
                growth,
                items,
                shares,
                price,
                peers,
                warnings + list(gordon.warnings),
                gordon=gordon,
                exit_tv=exit_tv,
            )
        tv_used = gordon.value
        tv_method = "gordon"
        if exit_tv.status is MetricStatus.READY:
            warnings.append("Exit-multiple TV shown separately; EV uses Gordon.")

    assert tv_used is not None and wacc.rate is not None
    n = len(fcff_vals)
    pvs: list[tuple[str, Decimal | None]] = []
    total = Decimal(0)
    for t, (yr, fcff) in enumerate(
        zip([y.year for y in forecast.years], fcff_vals, strict=True), start=1
    ):
        pv = fcff / ((Decimal(1) + wacc.rate) ** t)
        pvs.append((yr, pv))
        total += pv
    pv_tv = tv_used / ((Decimal(1) + wacc.rate) ** n)
    ev = total + pv_tv

    st, equity, vps, bw = _bridge_equity(ev, items, shares)
    warnings.extend(bw)

    pstatus = _price_status(price, vdate)
    price_comp: Decimal | None = None
    if (
        pstatus is not MetricStatus.NA
        and price
        and price.price is not None
        and vps is not None
        and price.price != 0
    ):
        price_comp = (vps - price.price) / price.price
        if pstatus is MetricStatus.QUALIFIED:
            warnings.append(
                f"Price as of {price.as_of} is older than {PRICE_STALE_DAYS} days; comparison Qualified."
            )

    peer_implied: list[tuple[str, Decimal | None, MetricStatus]] = []
    for p in peers:
        if p.value is None:
            peer_implied.append((p.peer_name + ":" + p.metric, None, MetricStatus.NA))
            continue
        if p.metric == "PE":
            if p.earnings is None or p.earnings <= 0:
                peer_implied.append((p.peer_name + ":PE", None, MetricStatus.NA))
            else:
                peer_implied.append((p.peer_name + ":PE", p.value, MetricStatus.READY))
        else:
            peer_implied.append((p.peer_name + ":" + p.metric, p.value, MetricStatus.READY))

    status = st
    if forecast.status is MetricStatus.BLOCKED:
        status = MetricStatus.BLOCKED
    elif forecast.status is MetricStatus.QUALIFIED and status is MetricStatus.READY:
        status = MetricStatus.QUALIFIED
    if pstatus is MetricStatus.QUALIFIED and status is MetricStatus.READY:
        status = MetricStatus.QUALIFIED

    ih = _val_hash(forecast, wacc, growth, terminal_method, exit_multiple, items, shares, price)
    return DcfResult(
        status=status,
        currency=forecast.currency,
        wacc=wacc.rate,
        growth=growth,
        fcff_by_year=tuple(fcff_pairs),
        pv_fcff_by_year=tuple(pvs),
        gordon_tv=gordon,
        exit_tv=exit_tv,
        tv_used=tv_used,
        tv_method_used=tv_method,
        pv_tv=pv_tv,
        enterprise_value=ev,
        equity_value=equity,
        value_per_share=vps,
        bridge_items=tuple(items),
        shares=shares,
        price=price,
        price_comparison=price_comp,
        price_status=pstatus,
        peer_multiples=tuple(peers),
        peer_implied=tuple(peer_implied),
        input_hash=ih,
        model_version=VALUATION_MODEL_VERSION,
        forecast_hash=forecast.input_hash,
        warnings=tuple(warnings),
    )


def _blocked(
    forecast: ForecastResult,
    wacc: WaccInput,
    growth: Decimal | None,
    items: list[BridgeItem],
    shares: ShareCount,
    price: PriceRef | None,
    peers: list[PeerMultiple],
    warnings: list[str],
    gordon: TerminalResult | None = None,
    exit_tv: TerminalResult | None = None,
) -> DcfResult:
    ih = _val_hash(forecast, wacc, growth, "gordon", None, items, shares, price)
    return DcfResult(
        status=MetricStatus.BLOCKED,
        currency=forecast.currency,
        wacc=wacc.rate,
        growth=growth,
        fcff_by_year=tuple((y.year, y.fcff) for y in forecast.years),
        pv_fcff_by_year=(),
        gordon_tv=gordon,
        exit_tv=exit_tv,
        tv_used=None,
        tv_method_used="",
        pv_tv=None,
        enterprise_value=None,
        equity_value=None,
        value_per_share=None,
        bridge_items=tuple(items),
        shares=shares,
        price=price,
        price_comparison=None,
        price_status=_price_status(price, date.today()),
        peer_multiples=tuple(peers),
        peer_implied=(),
        input_hash=ih,
        model_version=VALUATION_MODEL_VERSION,
        forecast_hash=forecast.input_hash,
        warnings=tuple(warnings),
    )


def _val_hash(
    forecast: ForecastResult,
    wacc: WaccInput,
    growth: Decimal | None,
    terminal_method: str,
    exit_multiple: Decimal | None,
    items: list[BridgeItem],
    shares: ShareCount,
    price: PriceRef | None,
) -> str:
    payload = {
        "vm": VALUATION_MODEL_VERSION,
        "fm": FORECAST_MODEL_VERSION,
        "fh": forecast.input_hash,
        "wacc": None if wacc.rate is None else format(wacc.rate, "f"),
        "ws": wacc.source,
        "wc": wacc.currency,
        "wb": wacc.basis,
        "g": None if growth is None else format(growth, "f"),
        "tm": terminal_method,
        "em": None if exit_multiple is None else format(exit_multiple, "f"),
        "bridge": [
            {
                "k": i.key,
                "a": None if i.amount is None else format(i.amount, "f"),
                "f": i.source_fact_id,
            }
            for i in items
        ],
        "sh": None if shares.shares is None else format(shares.shares, "f"),
        "pr": None if price is None or price.price is None else format(price.price, "f"),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def build_sensitivity_heatmap(
    forecast: ForecastResult,
    *,
    base_wacc: Decimal,
    base_g: Decimal,
    bridge_items: list[BridgeItem],
    shares: ShareCount,
    wacc_steps: int = 5,
    g_steps: int = 5,
    wacc_span: Decimal = Decimal("0.06"),
    g_span: Decimal = Decimal("0.04"),
    output: str = "value_per_share",
    currency: str = "XTS",
    wacc_source: str = "sensitivity",
) -> SensitivityHeatmap:
    """5x5 default heatmap; invalid WACC<=g cells are N/A (never interpolated)."""
    half_w = wacc_steps // 2
    half_g = g_steps // 2
    waccs = tuple(
        base_wacc + (i - half_w) * (wacc_span / Decimal(half_w or 1)) for i in range(wacc_steps)
    )
    gs = tuple(base_g + (i - half_g) * (g_span / Decimal(half_g or 1)) for i in range(g_steps))
    cells: list[HeatmapCell] = []
    for w in waccs:
        for g in gs:
            if w <= g:
                cells.append(HeatmapCell(w, g, None, MetricStatus.NA))
                continue
            dcf = run_valuation(
                forecast,
                wacc=WaccInput(w, wacc_source, currency, "nominal", ""),
                growth=g,
                bridge_items=bridge_items,
                shares=shares,
            )
            if dcf.status is MetricStatus.BLOCKED:
                cells.append(HeatmapCell(w, g, None, MetricStatus.NA, dcf))
            elif output == "enterprise_value":
                cells.append(
                    HeatmapCell(
                        w,
                        g,
                        dcf.enterprise_value,
                        MetricStatus.READY if dcf.enterprise_value is not None else MetricStatus.NA,
                        dcf,
                    )
                )
            else:
                cells.append(
                    HeatmapCell(
                        w,
                        g,
                        dcf.value_per_share,
                        MetricStatus.READY if dcf.value_per_share is not None else MetricStatus.NA,
                        dcf,
                    )
                )
    return SensitivityHeatmap(rows_wacc=waccs, cols_growth=gs, cells=tuple(cells), output=output)
