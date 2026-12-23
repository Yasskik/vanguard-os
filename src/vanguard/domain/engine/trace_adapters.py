"""Build trace DAGs from typed engine results, not from formatted UI values."""

from __future__ import annotations

from decimal import Decimal

from vanguard.domain.engine.bank_stress import StressCaseResult
from vanguard.domain.engine.bank_valuation import DdmResult, RiResult
from vanguard.domain.engine.banking import BankMetricResult
from vanguard.domain.engine.credit_dscr import CfadsResult, DscrResult
from vanguard.domain.engine.credit_schedule import ScheduleLine, ScheduleResult
from vanguard.domain.engine.forecast import ForecastResult, YearForecast
from vanguard.domain.engine.market import ResearchValue
from vanguard.domain.engine.portfolio import CalculationTrace
from vanguard.domain.engine.registry import FORMULA_REGISTRY
from vanguard.domain.engine.trace import (
    FormulaTrace,
    TraceNode,
    TraceOperation,
    build_trace,
    inputs_for,
)
from vanguard.domain.engine.valuation import DcfResult


def portfolio_trace(t: CalculationTrace) -> FormulaTrace:
    return build_trace(
        t.metric,
        t.version,
        t.status,
        t.value,
        t.unit,
        t.formula,
        tuple(
            TraceNode(
                f"op{i}",
                o.name,
                o.value,
                o.unit,
                source_ids=o.source_ids,
                as_of=o.date,
                note=o.note,
            )
            for i, o in enumerate(t.operands)
        ),
        as_of=t.as_of,
        substitution=t.substitution,
        dependencies=t.input_ids,
        warnings=t.warnings,
        complete=bool(t.operands),
    )


def research_trace(t: ResearchValue) -> FormulaTrace:
    return build_trace(
        t.metric,
        t.version,
        t.status,
        t.value,
        t.unit,
        t.formula,
        t.trace_operands,
        as_of=t.trace_date,
        dependencies=t.inputs,
        warnings=(t.reason,) if t.reason else (),
        complete=bool(t.trace_operands),
    )


def bank_trace(m: BankMetricResult) -> FormulaTrace:
    entry = FORMULA_REGISTRY.get(m.metric_id)
    facts = dict(m.operand_facts)
    nodes = tuple(
        TraceNode(
            f"op{i}",
            name,
            value,
            facts[name].currency if name in facts else (m.currency or "As reported"),
            TraceOperation.OBSERVED if name in facts else TraceOperation.INPUT,
            source_ids=tuple(x for x in (facts[name].fact_id,) if x) if name in facts else (),
            as_of=facts[name].period_end if name in facts else m.period_end,
            scale=facts[name].scale if name in facts else 1,
            note=note + (f" | {facts[name].source_note}" if name in facts else ""),
        )
        for i, (name, value, note) in enumerate(m.operands)
    )
    return build_trace(
        m.metric_id,
        entry.version if entry else "not captured",
        m.status,
        m.value,
        m.unit,
        m.formula_text,
        nodes,
        as_of=m.period_end,
        warnings=m.warnings + tuple(x for x in (m.averaging, m.annualization) if x),
        complete=all(n.source_ids or n.value is None for n in nodes),
    )


def coverage_trace(c: CfadsResult, d: DscrResult, field: str) -> FormulaTrace:
    nodes = inputs_for(tuple((k, v) for k, v in c.build_up if k != "CFADS"), c.currency)
    cfads = TraceNode(
        "cfads",
        "Unadjusted CFADS",
        c.unadjusted,
        c.currency,
        TraceOperation.INTERMEDIATE,
        c.formula_text,
        tuple(x.id for x in nodes),
    )
    nodes += (cfads,)
    if field in {"adjusted", "adjusted_dscr"}:
        adjustments = tuple(
            TraceNode(
                f"adj{i}", a.description, a.amount, c.currency, note=f"{a.source} | {a.rationale}"
            )
            for i, a in enumerate(c.adjustments_applied)
        )
        nodes += adjustments
        nodes += (
            TraceNode(
                "adjusted",
                "Adjusted CFADS",
                c.adjusted,
                c.currency,
                TraceOperation.INTERMEDIATE,
                "CFADS + accepted adjustments",
                ("cfads", *(a.id for a in adjustments)),
            ),
        )
    if field in {"unadjusted", "adjusted"}:
        n = nodes[-1]
        return build_trace(
            c.metric_id,
            c.formula_version,
            c.status,
            n.value,
            c.currency,
            n.expression,
            nodes,
            as_of=c.period_label,
            warnings=c.warnings,
            root_children=(n.id,),
        )
    nodes += (TraceNode("service", "Scheduled debt service", d.debt_service, d.currency),)
    if field == "debt_service":
        return build_trace(
            "CREDIT.DebtService",
            d.formula_version,
            d.status,
            d.debt_service,
            d.currency,
            "Scheduled debt service (same period)",
            (nodes[-1],),
            as_of=d.period_label,
            warnings=d.warnings,
            complete=False,
        )
    value = d.adjusted_dscr if field == "adjusted_dscr" else d.unadjusted_dscr
    return build_trace(
        d.metric_id,
        d.formula_version,
        d.status,
        value,
        "x",
        d.formula_text,
        nodes,
        as_of=d.period_label,
        warnings=c.warnings + d.warnings,
        root_children=("adjusted" if field == "adjusted_dscr" else "cfads", "service"),
    )


def schedule_trace(
    s: ScheduleResult, line: ScheduleLine, field: str, currency: str
) -> FormulaTrace:
    specs = {
        "opening": ("Opening balance from facility schedule", ("opening",)),
        "interest": (
            "Opening × periodic rate (schedule rounding policy)",
            ("opening", "periodic_rate"),
        ),
        "principal": (
            "Principal from selected amortization method and rounding policy",
            ("opening", "principal"),
        ),
        "debt_service": (
            "Interest + principal + balloon + fees",
            ("interest", "principal", "balloon", "fees"),
        ),
        "closing": ("Opening − principal − balloon", ("opening", "principal", "balloon")),
    }
    formula, fields = specs[field]
    nodes = tuple(
        TraceNode(
            f"op{i}", key, getattr(line, key), "fraction" if key == "periodic_rate" else currency
        )
        for i, key in enumerate(fields)
    )
    return build_trace(
        f"CREDIT.Schedule.{field}",
        s.model_version,
        s.status,
        getattr(line, field),
        currency,
        formula,
        nodes,
        as_of=line.payment_date,
        input_hash=s.input_hash,
        warnings=s.warnings + ((line.note,) if line.note else ()),
        complete=field not in {"opening", "principal"},
    )


# The same variables and operations as run_forecast. A missing capture is marked partial;
# this mapping does not calculate financial values or guess missing historical inputs.
FORECAST_SPECS: dict[str, tuple[str, tuple[str, ...]]] = {
    "revenue": ("opening_revenue × (1 + growth)", ("opening_revenue", "growth")),
    "cogs": ("revenue × cogs_rate", ("revenue", "cogs_rate")),
    "opex": ("revenue × opex_rate", ("revenue", "opex_rate")),
    "ebit": ("revenue − cogs − opex", ("revenue", "cogs", "opex")),
    "interest": ("opening_debt × interest_rate", ("opening_debt", "interest_rate")),
    "ebt": ("ebit − interest", ("ebit", "interest")),
    "tax": ("max(ebt, 0) × tax_rate", ("ebt", "tax_rate")),
    "net_income": ("ebt − tax", ("ebt", "tax")),
    "receivables": ("revenue × dso / days", ("revenue", "dso", "days")),
    "inventory": ("cogs × dio / days", ("cogs", "dio", "days")),
    "payables": ("cogs × dpo / days", ("cogs", "dpo", "days")),
    "depreciation": (
        "opening_fixed_assets × depreciation_rate",
        ("opening_fixed_assets", "depreciation_rate"),
    ),
    "capex": ("revenue × capex_rate", ("revenue", "capex_rate")),
    "net_fixed_assets": (
        "opening_fixed_assets + capex − depreciation",
        ("opening_fixed_assets", "capex", "depreciation"),
    ),
    "debt": ("opening_debt + draws − repayments", ("opening_debt", "draws", "repayments")),
    "dividends": (
        "Explicit dividend amount or positive net income × payout; otherwise zero",
        ("net_income",),
    ),
    "equity": (
        "opening_equity + net_income − dividends + equity_issuance",
        ("opening_equity", "net_income", "dividends", "equity_issuance"),
    ),
    "cash": ("opening_cash + cfo + cfi + cff", ("opening_cash", "cfo", "cfi", "cff")),
    "current_assets": ("cash + receivables + inventory", ("cash", "receivables", "inventory")),
    "total_assets": ("current_assets + net_fixed_assets", ("current_assets", "net_fixed_assets")),
    "total_liabilities": ("payables + debt", ("payables", "debt")),
    "cfo": (
        "net_income + depreciation − delta_receivables − delta_inventory + delta_payables",
        ("net_income", "depreciation", "delta_receivables", "delta_inventory", "delta_payables"),
    ),
    "cfi": ("−capex", ("capex",)),
    "cff": (
        "draws − repayments − dividends + equity_issuance",
        ("draws", "repayments", "dividends", "equity_issuance"),
    ),
    "delta_nwc": (
        "delta_receivables + delta_inventory − delta_payables",
        ("delta_receivables", "delta_inventory", "delta_payables"),
    ),
    "fcff": (
        "ebit × (1 − tax_rate) + depreciation − capex − delta_nwc",
        ("ebit", "tax_rate", "depreciation", "capex", "delta_nwc"),
    ),
}


def forecast_trace(r: ForecastResult, y: YearForecast, field: str) -> FormulaTrace:
    captured = dict(y.trace_inputs)
    formula, keys = FORECAST_SPECS[field]

    def operand(key: str) -> TraceNode:
        unit = (
            "fraction"
            if key.endswith("_rate") or key == "growth"
            else ("days" if key in {"days", "dso", "dio", "dpo"} else r.currency)
        )
        value = captured.get(key, getattr(y, key, None))
        children: tuple[str, ...] = ()
        return TraceNode(key, key.replace("_", " "), value, unit, children=children, as_of=y.year)

    nodes = tuple(operand(key) for key in keys)
    root_children: tuple[str, ...] | None = None
    if field == "fcff":
        leaves = tuple(
            operand(key)
            for key in (
                "revenue",
                "cogs",
                "opex",
                "delta_receivables",
                "delta_inventory",
                "delta_payables",
            )
        )
        nested = (
            TraceNode(
                "ebit",
                "EBIT",
                y.ebit,
                r.currency,
                TraceOperation.INTERMEDIATE,
                "revenue − cogs − opex",
                ("revenue", "cogs", "opex"),
            ),
            TraceNode(
                "delta_nwc",
                "Change in operating NWC",
                y.delta_nwc,
                r.currency,
                TraceOperation.INTERMEDIATE,
                "delta_receivables + delta_inventory − delta_payables",
                ("delta_receivables", "delta_inventory", "delta_payables"),
            ),
        )
        nodes = (*leaves, *(n for n in nodes if n.id not in {"ebit", "delta_nwc"}), *nested)
        root_children = keys
    return build_trace(
        "CORP.FCFF" if field == "fcff" else f"FORECAST.{field}",
        r.model_version,
        y.status,
        getattr(y, field),
        r.currency,
        formula,
        nodes,
        as_of=y.year,
        dependencies=r.historical_revision_ids,
        input_hash=r.input_hash,
        warnings=y.warnings + r.warnings,
        root_children=root_children,
        complete=field != "dividends" and all(n.value is not None for n in nodes),
    )


def dcf_trace(r: DcfResult, key: str) -> FormulaTrace:
    # Construct a DAG using stored PVs, terminal values, bridge and share count.
    nodes: list[TraceNode] = [
        TraceNode("wacc", "WACC", r.wacc, "fraction", TraceOperation.ASSUMPTION),
        TraceNode("growth", "Perpetual growth", r.growth, "fraction", TraceOperation.ASSUMPTION),
    ]
    pv_ids: list[str] = []
    observed_keys: dict[str, str] = {}
    for i, (year, fcff) in enumerate(r.fcff_by_year, 1):
        ids = f"fcff{i}", f"year{i}", f"pv{i}"
        nodes.append(TraceNode(ids[0], f"FCFF FY{year}", fcff, r.currency, as_of=year))
        nodes.append(TraceNode(ids[1], "Discount period", Decimal(i), "years"))
        observed_keys[f"FCFF FY{year}"] = ids[0]
        if year in dict(r.pv_fcff_by_year):
            nodes.append(
                TraceNode(
                    ids[2],
                    f"PV FCFF FY{year}",
                    dict(r.pv_fcff_by_year)[year],
                    r.currency,
                    TraceOperation.INTERMEDIATE,
                    "FCFF / (1 + WACC)^t",
                    (ids[0], "wacc", ids[1]),
                )
            )
            pv_ids.append(ids[2])
            observed_keys[f"PV FCFF FY{year}"] = ids[2]
    for name, tv in (("gordon", r.gordon_tv), ("exit", r.exit_tv)):
        if tv is not None:
            nodes.append(
                TraceNode(
                    name,
                    f"{name} terminal value",
                    tv.value,
                    r.currency,
                    TraceOperation.INTERMEDIATE,
                    tv.formula_text,
                    (f"fcff{len(r.fcff_by_year)}", "wacc", "growth")
                    if name == "gordon" and r.fcff_by_year
                    else (),
                )
            )
            observed_keys[
                f"Gordon TV ({tv.status.value})"
                if name == "gordon"
                else "Exit-multiple TV (separate)"
            ] = name
    nodes.append(
        TraceNode(
            "tv",
            "Selected terminal value",
            r.tv_used,
            r.currency,
            TraceOperation.INTERMEDIATE,
            r.tv_method_used,
            tuple(
                n.id
                for n in nodes
                if n.id == ("gordon" if r.tv_method_used == "gordon" else "exit")
            ),
        )
    )
    nodes.extend(
        (
            TraceNode("horizon", "Forecast horizon", Decimal(len(r.fcff_by_year)), "years"),
            TraceNode(
                "pv_tv",
                "PV of TV",
                r.pv_tv,
                r.currency,
                TraceOperation.INTERMEDIATE,
                "TV / (1 + WACC)^n",
                ("tv", "wacc", "horizon"),
            ),
            TraceNode(
                "ev",
                "Enterprise value",
                r.enterprise_value,
                r.currency,
                TraceOperation.INTERMEDIATE,
                "Sum PV FCFF + PV TV",
                (*pv_ids, "pv_tv"),
            ),
        )
    )
    bridge_ids = []
    for i, item in enumerate(r.bridge_items):
        bid = f"bridge{i}"
        bridge_ids.append(bid)
        nodes.append(
            TraceNode(
                bid,
                item.label,
                item.amount,
                r.currency,
                TraceOperation.OBSERVED,
                source_ids=(item.source_fact_id,) if item.source_fact_id else (),
                as_of=item.as_of,
                note=("Add" if item.key in {"excess_cash", "other_nonop_assets"} else "Subtract")
                + f" | {item.source}",
            )
        )
        observed_keys[f"Bridge: {item.label}"] = bid
    nodes.extend(
        (
            TraceNode(
                "eq",
                "Equity value",
                r.equity_value,
                r.currency,
                TraceOperation.INTERMEDIATE,
                "EV + non-operating assets − claims",
                ("ev", *bridge_ids),
            ),
            TraceNode(
                "shares",
                "Shares",
                r.shares.shares,
                "shares",
                TraceOperation.OBSERVED,
                as_of=r.shares.as_of,
                note=r.shares.source,
            ),
            TraceNode(
                "vps",
                "Value per share",
                r.value_per_share,
                f"{r.currency}/share",
                TraceOperation.INTERMEDIATE,
                "Equity / shares",
                ("eq", "shares"),
            ),
            TraceNode(
                "price",
                "Dated price",
                r.price.price if r.price else None,
                f"{r.currency}/share",
                TraceOperation.OBSERVED,
                as_of=r.price.as_of if r.price else "",
                note=r.price.source if r.price else "",
            ),
            TraceNode(
                "comparison",
                "Price comparison",
                r.price_comparison,
                "fraction",
                TraceOperation.INTERMEDIATE,
                "(VPS − price) / price",
                ("vps", "price"),
            ),
        )
    )
    observed_keys.update(
        {
            "PV of TV": "pv_tv",
            "Enterprise value": "ev",
            "Equity value": "eq",
            "Value per share": "vps",
            f"Shares ({r.shares.as_of})": "shares",
            "Upside/(downside) vs price (not a recommendation)": "comparison",
            "g": "growth",
        }
    )
    root_id = observed_keys.get(key, key)
    by_id = {n.id: n for n in nodes}
    selected = by_id[root_id]
    keep: set[str] = set()

    def visit(nid: str) -> None:
        if nid not in keep:
            keep.add(nid)
            for child in by_id[nid].children:
                visit(child)

    visit(root_id)
    return build_trace(
        {"ev": "CORP.DCF_EV", "eq": "CORP.EquityBridge", "gordon": "CORP.DCF_TERMINAL"}.get(
            root_id, f"DCF.{root_id}"
        ),
        r.model_version,
        r.status,
        selected.value,
        selected.unit,
        selected.expression or "Stored input / forecast output",
        tuple(n for n in nodes if n.id in keep),
        dependencies=(r.forecast_hash,),
        input_hash=r.input_hash,
        warnings=r.warnings,
        root_children=(root_id,),
        complete="exit" not in keep
        and not any(n.id.startswith("fcff") for n in nodes if n.id in keep),
    )


def ddm_trace(d: DdmResult, currency: str, version: str) -> FormulaTrace:
    nodes = list(inputs_for((("Ke", d.ke), ("g", d.g)), "fraction"))
    for i, (year, dps, pv) in enumerate(d.stages):
        nodes.append(TraceNode(f"dps{i}", f"DPS {year}", dps, currency))
        nodes.append(
            TraceNode(
                f"pv{i}",
                f"PV stage {year}",
                pv,
                currency,
                TraceOperation.INTERMEDIATE,
                d.formula_text,
                ("op0", "op1", f"dps{i}"),
            )
        )
    return build_trace(
        "BANK.DDM",
        version,
        d.status,
        d.value_per_share,
        f"{currency}/share",
        d.formula_text,
        tuple(nodes),
        warnings=d.warnings,
        complete=len(d.stages) == 1,
    )


def ri_trace(r: RiResult, currency: str, version: str) -> FormulaTrace:
    nodes = [
        TraceNode("ke", "Ke", r.ke, "fraction"),
        TraceNode("book", "Opening book equity", r.opening_book, currency),
    ]
    for i, (year, ni, div, book, ri) in enumerate(r.periods):
        for name, value in (
            ("net_income", ni),
            ("dividends", div),
            ("closing_book", book),
            ("residual_income", ri),
            ("pv_ri", dict(r.pv_ri).get(year)),
        ):
            nodes.append(TraceNode(f"{name}{i}", f"{name} {year}", value, currency))
    nodes.append(TraceNode("tv", "Terminal PV", r.terminal_pv, currency))
    return build_trace(
        "BANK.RI",
        version,
        r.status,
        r.value,
        currency,
        r.formula_text,
        tuple(nodes),
        warnings=r.warnings + r.clean_surplus_exceptions,
        complete=False,
    )


def stress_trace(r: StressCaseResult, field: str) -> FormulaTrace:
    specs = {
        "pre_tax_profit": (
            "NII + fee income − operating expense − impairment",
            ("net_interest_income", "fee_income", "operating_expense", "impairment_charge"),
        ),
        "net_income": ("Pre-tax profit − tax", ("pre_tax_profit", "tax")),
        "closing_equity": (
            "Opening equity + net income − dividends + capital action",
            ("opening_equity", "net_income", "dividends", "capital_action"),
        ),
        "deposits_closing": (
            "Opening deposits − deposit outflow",
            ("deposits_opening", "deposit_outflow"),
        ),
        "roe_avg_equity": (
            "Net income / average opening and closing equity",
            ("net_income", "opening_equity", "closing_equity"),
        ),
    }
    formula, operands = specs.get(field, ("Scenario assumption / modeled output", ()))
    nodes = inputs_for(tuple((k, getattr(r, k)) for k in operands), r.currency)
    return build_trace(
        f"BANK.Stress.{field}",
        r.model_version,
        r.status,
        getattr(r, field),
        "fraction" if field == "roe_avg_equity" else r.currency,
        formula,
        nodes,
        scope=r.case,
        input_hash=r.input_hash,
        warnings=r.warnings,
        complete=bool(operands) and all(n.value is not None for n in nodes),
    )
