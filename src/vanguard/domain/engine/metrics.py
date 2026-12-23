"""Pure Decimal historical financial calculations, bridges, and common-size/YoY. Pure domain."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, localcontext

from vanguard.domain.amount import ValueState
from vanguard.domain.engine.periods import (
    PeriodBundle,
    check_comparative_eligibility,
    check_single_period_eligibility,
)
from vanguard.domain.engine.registry import FORMULA_REGISTRY, REGISTRY_VERSION
from vanguard.domain.engine.results import (
    BridgeStep,
    MetricResult,
    MetricStatus,
    Operand,
)

CALC_PRECISION = 28


def _op(name: str, account_id: str, bundle: PeriodBundle | None) -> Operand:
    if bundle is None:
        return Operand(
            name=name,
            account_id=account_id,
            fact_id=None,
            revision_id=None,
            period_end="",
            value=None,
            value_state=ValueState.MISSING,
            currency="",
            scale=1,
            source_id=None,
            source_locator="",
        )
    f = bundle.fact_for(account_id)
    if f is None:
        return Operand(
            name=name,
            account_id=account_id,
            fact_id=None,
            revision_id=bundle.revision.id,
            period_end=bundle.period.period_end,
            value=None,
            value_state=ValueState.MISSING,
            currency=bundle.currency,
            scale=1,
            source_id=None,
            source_locator="",
        )
    return Operand(
        name=name,
        account_id=account_id,
        fact_id=f.id,
        revision_id=bundle.revision.id,
        period_end=bundle.period.period_end,
        value=bundle.decimal_for(account_id),
        value_state=f.value_state,
        currency=f.currency,
        scale=f.scale,
        source_id=f.source_id,
        source_locator=f.source_locator,
    )


def _input_hash(metric_id: str, version: str, operands: tuple[Operand, ...]) -> str:
    payload = {
        "registry": REGISTRY_VERSION,
        "metric_id": metric_id,
        "version": version,
        "operands": [
            {
                "name": o.name,
                "rev": o.revision_id,
                "period": o.period_end,
                "val": format(o.value, "f") if o.value is not None else None,
                "state": o.value_state.value,
                "curr": o.currency,
            }
            for o in operands
        ],
    }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _make_result(
    metric_id: str,
    bundle: PeriodBundle,
    *,
    value: Decimal | None,
    status: MetricStatus,
    operands: tuple[Operand, ...],
    dep_revs: tuple[str, ...],
    warnings: list[str],
    unit_override: str | None = None,
    average_denominator: Decimal | None = None,
) -> MetricResult:
    entry = FORMULA_REGISTRY[metric_id]
    unit = unit_override or (bundle.currency if entry.unit == "currency" else entry.unit)
    final_status = status
    final_warnings = list(warnings)
    if bundle.stale and final_status in {MetricStatus.READY, MetricStatus.QUALIFIED}:
        final_status = MetricStatus.STALE
        final_warnings.append(
            f"Stale: {bundle.stale_reason or 'upstream statement revision superseded'}"
        )
    return MetricResult(
        metric_id=metric_id,
        formula_version=entry.version,
        value=value,
        unit=unit,
        status=final_status,
        period_start=bundle.period.period_start,
        period_end=bundle.period.period_end,
        period_type=bundle.period.period_type,
        scope=bundle.period.scope,
        basis=bundle.period.basis,
        currency=bundle.currency,
        scale=1,
        formula_text=entry.expression,
        operands=operands,
        dependency_revision_ids=dep_revs,
        warnings=tuple(final_warnings),
        input_hash=_input_hash(metric_id, entry.version, operands),
        average_denominator=average_denominator,
    )


def _div_ratio(
    metric_id: str,
    bundle: PeriodBundle,
    num: Operand,
    den: Operand,
    *,
    negative_den_policy: str,  # "na" | "qualified"
    dep_revs: tuple[str, ...],
    blocks: list[str],
    extra_operands: tuple[Operand, ...] = (),
) -> MetricResult:
    ops = (num, den, *extra_operands)
    if blocks:
        return _make_result(
            metric_id,
            bundle,
            value=None,
            status=MetricStatus.BLOCKED,
            operands=ops,
            dep_revs=dep_revs,
            warnings=blocks,
        )
    if num.value is None or den.value is None:
        return _make_result(
            metric_id,
            bundle,
            value=None,
            status=MetricStatus.NA,
            operands=ops,
            dep_revs=dep_revs,
            warnings=["Missing required operand; no proxy substituted."],
        )
    if den.value == 0:
        return _make_result(
            metric_id,
            bundle,
            value=None,
            status=MetricStatus.NA,
            operands=ops,
            dep_revs=dep_revs,
            warnings=["Denominator is zero; ratio is N/A."],
        )
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        val = num.value / den.value
    if den.value < 0:
        if negative_den_policy == "na":
            return _make_result(
                metric_id,
                bundle,
                value=None,
                status=MetricStatus.NA,
                operands=ops,
                dep_revs=dep_revs,
                warnings=[f"Denominator ({den.name}) is negative; ratio is N/A."],
            )
        return _make_result(
            metric_id,
            bundle,
            value=val,
            status=MetricStatus.QUALIFIED,
            operands=ops,
            dep_revs=dep_revs,
            warnings=[
                (
                    f"Negative denominator ({den.name} = {format(den.value, 'f')}); "
                    "value is Qualified and requires analyst explanation."
                )
            ],
        )
    return _make_result(
        metric_id,
        bundle,
        value=val,
        status=MetricStatus.READY,
        operands=ops,
        dep_revs=dep_revs,
        warnings=[],
    )


def _avg_return(
    metric_id: str,
    current: PeriodBundle,
    prior: PeriodBundle | None,
    num_acct: str,
    bal_acct: str,
    blocks: list[str],
    comp_blocks: list[str],
) -> MetricResult:
    op_num = _op(num_acct, num_acct, current)
    op_open = _op(f"opening_{bal_acct}", bal_acct, prior)
    op_close = _op(f"closing_{bal_acct}", bal_acct, current)
    ops = (op_num, op_open, op_close)
    dep_revs = (
        (current.revision.id, prior.revision.id) if prior is not None else (current.revision.id,)
    )
    all_blocks = [*blocks, *comp_blocks]
    if all_blocks:
        return _make_result(
            metric_id,
            current,
            value=None,
            status=MetricStatus.BLOCKED,
            operands=ops,
            dep_revs=dep_revs,
            warnings=all_blocks,
        )
    if op_open.value is None:
        return _make_result(
            metric_id,
            current,
            value=None,
            status=MetricStatus.NA,
            operands=ops,
            dep_revs=dep_revs,
            warnings=[
                "No verified comparable opening balance; no silent ending-balance proxy (G006)."
            ],
        )
    if op_num.value is None or op_close.value is None:
        return _make_result(
            metric_id,
            current,
            value=None,
            status=MetricStatus.NA,
            operands=ops,
            dep_revs=dep_revs,
            warnings=["Missing numerator or closing balance."],
        )
    with localcontext() as ctx:
        ctx.prec = CALC_PRECISION
        avg_bal = (op_open.value + op_close.value) / Decimal(2)
        if avg_bal == 0:
            return _make_result(
                metric_id,
                current,
                value=None,
                status=MetricStatus.NA,
                operands=ops,
                dep_revs=dep_revs,
                average_denominator=avg_bal,
                warnings=["Average denominator is zero; ratio is N/A."],
            )
        val = op_num.value / avg_bal
    if avg_bal < 0:
        return _make_result(
            metric_id,
            current,
            value=val,
            status=MetricStatus.QUALIFIED,
            operands=ops,
            dep_revs=dep_revs,
            average_denominator=avg_bal,
            warnings=[
                (
                    f"Negative average {bal_acct} ({format(avg_bal, 'f')}); "
                    "value is Qualified and must be explained, not hidden."
                )
            ],
        )
    return _make_result(
        metric_id,
        current,
        value=val,
        status=MetricStatus.READY,
        operands=ops,
        dep_revs=dep_revs,
        average_denominator=avg_bal,
        warnings=[],
    )


def compute_all_metrics(
    current: PeriodBundle, prior: PeriodBundle | None = None
) -> list[MetricResult]:
    """Compute all Level 03 registered corporate metrics for one annual period."""
    blocks = check_single_period_eligibility(current)
    comp_blocks = check_comparative_eligibility(current, prior)
    dep_single = (current.revision.id,)
    dep_comp = (
        (current.revision.id, prior.revision.id) if prior is not None else (current.revision.id,)
    )
    results: list[MetricResult] = []

    # 1. FS.NWC (broad)
    ca = _op("current_assets", "current_assets", current)
    cl = _op("current_liabilities", "current_liabilities", current)
    if blocks:
        results.append(
            _make_result(
                "FS.NWC",
                current,
                value=None,
                status=MetricStatus.BLOCKED,
                operands=(ca, cl),
                dep_revs=dep_single,
                warnings=blocks,
            )
        )
    elif ca.value is None or cl.value is None:
        results.append(
            _make_result(
                "FS.NWC",
                current,
                value=None,
                status=MetricStatus.NA,
                operands=(ca, cl),
                dep_revs=dep_single,
                warnings=["Missing current_assets or current_liabilities."],
            )
        )
    else:
        results.append(
            _make_result(
                "FS.NWC",
                current,
                value=ca.value - cl.value,
                status=MetricStatus.READY,
                operands=(ca, cl),
                dep_revs=dep_single,
                warnings=[],
            )
        )

    # 2. FS.OPERATING_NWC (non-cash)
    rec = _op("receivables", "receivables", current)
    inv = _op("inventory", "inventory", current)
    if blocks:
        results.append(
            _make_result(
                "FS.OPERATING_NWC",
                current,
                value=None,
                status=MetricStatus.BLOCKED,
                operands=(rec, inv, cl),
                dep_revs=dep_single,
                warnings=blocks,
            )
        )
    elif rec.value is None or inv.value is None or cl.value is None:
        results.append(
            _make_result(
                "FS.OPERATING_NWC",
                current,
                value=None,
                status=MetricStatus.NA,
                operands=(rec, inv, cl),
                dep_revs=dep_single,
                warnings=["Missing receivables, inventory, or current_liabilities."],
            )
        )
    else:
        results.append(
            _make_result(
                "FS.OPERATING_NWC",
                current,
                value=(rec.value + inv.value) - cl.value,
                status=MetricStatus.QUALIFIED,
                operands=(rec, inv, cl),
                dep_revs=dep_single,
                warnings=[
                    "Proxy: total current liabilities may include financing liabilities; operating payables are not isolated."
                ],
            )
        )

    # 3. FS.CURRENT_RATIO
    results.append(
        _div_ratio(
            "FS.CURRENT_RATIO",
            current,
            ca,
            cl,
            negative_den_policy="na",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )

    # 4. FS.QUICK_RATIO = (cash + receivables) / current_liabilities
    cash = _op("cash", "cash", current)
    liquid_val = (
        (cash.value + rec.value) if (cash.value is not None and rec.value is not None) else None
    )
    liquid_op = Operand(
        name="cash_plus_receivables",
        account_id="cash+receivables",
        fact_id=cash.fact_id,
        revision_id=current.revision.id,
        period_end=current.period.period_end,
        value=liquid_val,
        value_state=ValueState.ENTERED if liquid_val is not None else ValueState.MISSING,
        currency=current.currency,
        scale=1,
        source_id=cash.source_id,
        source_locator=cash.source_locator,
    )
    results.append(
        _div_ratio(
            "FS.QUICK_RATIO",
            current,
            liquid_op,
            cl,
            negative_den_policy="na",
            dep_revs=dep_single,
            blocks=blocks,
            extra_operands=(cash, rec),
        )
    )

    # 5-7. Margins (Gross, Operating, Net)
    rev = _op("revenue", "revenue", current)
    gp = _op("gross_profit", "gross_profit", current)
    ebit = _op("ebit", "ebit", current)
    ni = _op("net_income", "net_income", current)
    results.append(
        _div_ratio(
            "FS.GROSS_MARGIN",
            current,
            gp,
            rev,
            negative_den_policy="na",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )
    results.append(
        _div_ratio(
            "FS.OPERATING_MARGIN",
            current,
            ebit,
            rev,
            negative_den_policy="na",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )
    results.append(
        _div_ratio(
            "FS.NET_MARGIN",
            current,
            ni,
            rev,
            negative_den_policy="na",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )

    # 8-9. ROE and ROA (require comparable opening balance -> G005/G006)
    results.append(
        _avg_return("FS.ROE", current, prior, "net_income", "equity", blocks, comp_blocks)
    )
    results.append(
        _avg_return("FS.ROA", current, prior, "net_income", "total_assets", blocks, comp_blocks)
    )

    # 10-11. Leverage (Debt/Equity, Total Liabilities/Equity -> negative equity Qualified)
    debt = _op("noncurrent_debt", "noncurrent_debt", current)
    tliab = _op("total_liabilities", "total_liabilities", current)
    eq = _op("equity", "equity", current)
    results.append(
        _div_ratio(
            "FS.DEBT_TO_EQUITY",
            current,
            debt,
            eq,
            negative_den_policy="qualified",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )
    results.append(
        _div_ratio(
            "FS.LIAB_TO_EQUITY",
            current,
            tliab,
            eq,
            negative_den_policy="qualified",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )

    # 12. FS.REVENUE_GROWTH (YoY)
    rev_prior = _op("prior_revenue", "revenue", prior)
    all_comp = [*blocks, *comp_blocks]
    if all_comp:
        results.append(
            _make_result(
                "FS.REVENUE_GROWTH",
                current,
                value=None,
                status=MetricStatus.BLOCKED,
                operands=(rev, rev_prior),
                dep_revs=dep_comp,
                warnings=all_comp,
            )
        )
    elif rev.value is None or rev_prior.value is None:
        results.append(
            _make_result(
                "FS.REVENUE_GROWTH",
                current,
                value=None,
                status=MetricStatus.NA,
                operands=(rev, rev_prior),
                dep_revs=dep_comp,
                warnings=["Prior period revenue missing."],
            )
        )
    elif rev_prior.value == 0:
        results.append(
            _make_result(
                "FS.REVENUE_GROWTH",
                current,
                value=None,
                status=MetricStatus.NA,
                operands=(rev, rev_prior),
                dep_revs=dep_comp,
                warnings=["Prior revenue is zero; growth is N/A."],
            )
        )
    else:
        with localcontext() as ctx:
            ctx.prec = CALC_PRECISION
            g = (rev.value - rev_prior.value) / abs(rev_prior.value)
        st = MetricStatus.QUALIFIED if rev_prior.value < 0 else MetricStatus.READY
        w = ["Prior revenue was negative; growth is Qualified."] if rev_prior.value < 0 else []
        results.append(
            _make_result(
                "FS.REVENUE_GROWTH",
                current,
                value=g,
                status=st,
                operands=(rev, rev_prior),
                dep_revs=dep_comp,
                warnings=w,
            )
        )

    # 13. FS.CASH_CONVERSION (CFO / net_income -> negative NI Qualified)
    cfo = _op("cfo", "cfo", current)
    results.append(
        _div_ratio(
            "FS.CASH_CONVERSION",
            current,
            cfo,
            ni,
            negative_den_policy="qualified",
            dep_revs=dep_single,
            blocks=blocks,
        )
    )

    # 14. FS.ACCRUALS = (net_income - cfo) / avg(total_assets)
    ta_open = _op("opening_total_assets", "total_assets", prior)
    ta_close = _op("closing_total_assets", "total_assets", current)
    acc_ops = (ni, cfo, ta_open, ta_close)
    if all_comp:
        results.append(
            _make_result(
                "FS.ACCRUALS",
                current,
                value=None,
                status=MetricStatus.BLOCKED,
                operands=acc_ops,
                dep_revs=dep_comp,
                warnings=all_comp,
            )
        )
    elif ni.value is None or cfo.value is None or ta_open.value is None or ta_close.value is None:
        results.append(
            _make_result(
                "FS.ACCRUALS",
                current,
                value=None,
                status=MetricStatus.NA,
                operands=acc_ops,
                dep_revs=dep_comp,
                warnings=["Missing net_income, cfo, or opening/closing total_assets."],
            )
        )
    else:
        with localcontext() as ctx:
            ctx.prec = CALC_PRECISION
            avg_ta = (ta_open.value + ta_close.value) / Decimal(2)
            if avg_ta == 0:
                results.append(
                    _make_result(
                        "FS.ACCRUALS",
                        current,
                        value=None,
                        status=MetricStatus.NA,
                        operands=acc_ops,
                        dep_revs=dep_comp,
                        warnings=["Average total assets is zero."],
                    )
                )
            else:
                acc_val = (ni.value - cfo.value) / avg_ta
                st = MetricStatus.QUALIFIED if avg_ta < 0 else MetricStatus.READY
                w = ["Negative average total assets; Qualified."] if avg_ta < 0 else []
                results.append(
                    _make_result(
                        "FS.ACCRUALS",
                        current,
                        value=acc_val,
                        status=st,
                        operands=acc_ops,
                        dep_revs=dep_comp,
                        warnings=w,
                    )
                )

    return results


def compute_working_capital_bridge(
    current: PeriodBundle, prior: PeriodBundle | None
) -> list[BridgeStep]:
    """Waterfall from prior NWC to current NWC by component (cash, receivables, inventory, payables)."""
    if prior is None:
        return []
    p_ca, p_cl = prior.decimal_for("current_assets"), prior.decimal_for("current_liabilities")
    c_ca, c_cl = current.decimal_for("current_assets"), current.decimal_for("current_liabilities")
    if None in (p_ca, p_cl, c_ca, c_cl):
        return []
    assert p_ca is not None and p_cl is not None and c_ca is not None and c_cl is not None
    open_nwc = p_ca - p_cl
    close_nwc = c_ca - c_cl

    def delta(acct: str, negate: bool = False) -> Decimal | None:
        a, b = current.decimal_for(acct), prior.decimal_for(acct)
        if a is None or b is None:
            return None
        d = a - b
        return -d if negate else d

    return [
        BridgeStep(f"Opening NWC ({prior.period.period_end[:4]})", open_nwc, True),
        BridgeStep("Δ Cash", delta("cash"), False),
        BridgeStep("Δ Receivables", delta("receivables"), False),
        BridgeStep("Δ Inventory", delta("inventory"), False),
        BridgeStep("Δ Current Liab.", delta("current_liabilities", negate=True), False),
        BridgeStep(f"Closing NWC ({current.period.period_end[:4]})", close_nwc, True),
    ]


def compute_profit_to_cash_bridge(
    current: PeriodBundle, prior: PeriodBundle | None
) -> list[BridgeStep]:
    """Waterfall from Net Income -> +D&A -> working capital changes -> CFO."""
    ni = current.decimal_for("net_income")
    cfo = current.decimal_for("cfo")
    if ni is None or cfo is None:
        return []
    da = current.decimal_for("depreciation")

    def wc_cash_effect(acct: str, asset: bool) -> Decimal | None:
        if prior is None:
            return None
        a, b = current.decimal_for(acct), prior.decimal_for(acct)
        if a is None or b is None:
            return None
        # Increase in asset is cash outflow (-); increase in liability is cash inflow (+)
        return (b - a) if asset else (a - b)

    steps = [
        BridgeStep("Net Income", ni, True),
        BridgeStep("+ D&A", da, False),
        BridgeStep("Δ Receivables", wc_cash_effect("receivables", True), False),
        BridgeStep("Δ Inventory", wc_cash_effect("inventory", True), False),
        BridgeStep("Δ Payables", wc_cash_effect("current_liabilities", False), False),
        BridgeStep("Operating Cash Flow", cfo, True),
    ]
    return steps
