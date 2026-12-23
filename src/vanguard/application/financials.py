"""Single authoritative Financial Analysis query and snapshot builder.

All Financials tables, KPI cards, charts, tooltips, companion CSV/XLSX exports,
and A4 PDF dossiers consume the exact same FinancialsView produced here.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

from vanguard.domain.amount import ValueState
from vanguard.domain.engine.metrics import (
    compute_all_metrics,
    compute_profit_to_cash_bridge,
    compute_working_capital_bridge,
)
from vanguard.domain.engine.periods import PeriodBundle
from vanguard.domain.engine.registry import REGISTRY_VERSION
from vanguard.domain.engine.results import (
    BridgeStep,
    ChartDataset,
    ChartSeries,
    MetricResult,
    MetricStatus,
    StatementRow,
)
from vanguard.domain.engine.trace import FormulaTrace, TraceNode, TraceOperation, build_trace
from vanguard.domain.entities import Issuer
from vanguard.domain.facts import (
    FactRecord,
    PeriodRecord,
    RevisionStatus,
    SourceDocumentMeta,
    StatementRevision,
)
from vanguard.infrastructure.repositories import companies_repo
from vanguard.infrastructure.repositories.analysis_repo import save_calculation_run
from vanguard.infrastructure.repositories.data_desk_repo import (
    list_facts,
    list_periods,
    list_revisions,
    list_source_documents,
    list_stale_markers,
)

STATEMENT_ORDER: list[tuple[str, str, str, str, bool]] = [
    ("IS", "revenue", "Revenue", "الإيرادات", False),
    ("IS", "cogs", "Cost of Goods Sold", "تكلفة المبيعات", False),
    ("IS", "gross_profit", "Gross Profit", "مجمل الربح", True),
    ("IS", "opex", "Operating Expenses", "المصاريف التشغيلية", False),
    ("IS", "ebit", "Operating Profit (EBIT)", "الربح التشغيلي", True),
    ("IS", "interest_expense", "Interest Expense", "مصاريف الفوائد", False),
    ("IS", "ebt", "Earnings Before Tax", "الربح قبل الضريبة", True),
    ("IS", "taxes", "Income Tax Expense", "ضريبة الدخل", False),
    ("IS", "net_income", "Net Income", "صافي الربح", True),
    ("BS", "cash", "Cash & Cash Equivalents", "النقد وما في حكمه", False),
    ("BS", "receivables", "Trade Receivables", "الذمم المدينة", False),
    ("BS", "inventory", "Inventory", "المخزون", False),
    ("BS", "current_assets", "Total Current Assets", "مجموع الأصول المتداولة", True),
    ("BS", "noncurrent_assets", "Non-Current Assets", "الأصول غير المتداولة", False),
    ("BS", "total_assets", "Total Assets", "مجموع الأصول", True),
    ("BS", "current_liabilities", "Total Current Liabilities", "مجموع المطلوبات المتداولة", True),
    ("BS", "noncurrent_debt", "Non-Current Debt", "الديون طويلة الأجل", False),
    ("BS", "total_liabilities", "Total Liabilities", "مجموع المطلوبات", True),
    ("BS", "equity", "Total Equity", "مجموع حقوق الملكية", True),
    (
        "BS",
        "total_liabilities_and_equity",
        "Total Liabilities & Equity",
        "المطلوبات وحقوق الملكية",
        True,
    ),
    ("CF", "cfo", "Operating Cash Flow (CFO)", "التدفق النقدي التشغيلي", True),
    ("CF", "cfi", "Investing Cash Flow (CFI)", "التدفق النقدي الاستثماري", False),
    ("CF", "cff", "Financing Cash Flow (CFF)", "التدفق النقدي التمويلي", False),
    ("CF", "other_cash", "Other / FX Cash Effects", "تأثيرات نقدية أخرى", False),
    ("CF", "net_change_cash", "Net Change in Cash", "صافي التغير في النقد", True),
]


@dataclass(frozen=True)
class FinancialsView:
    issuer: Issuer
    mode: str  # "restated" | "as-reported"
    run_id: str
    registry_version: str
    period_ends: list[str]
    currency: str
    revisions: list[StatementRevision]
    revision_ids: list[str]
    stale: bool
    stale_reasons: list[str]
    statement_rows: list[StatementRow]
    facts_by_cell: dict[tuple[str, str], FactRecord]
    metrics: list[MetricResult]
    metrics_by_period: dict[str, dict[str, MetricResult]]
    latest_metrics: dict[str, MetricResult]
    trend_chart: ChartDataset
    common_size_chart: ChartDataset
    wc_bridge: list[BridgeStep]
    profit_to_cash_bridge: list[BridgeStep]
    sources_by_id: dict[str, SourceDocumentMeta]
    input_hash: str
    statement_traces: dict[tuple[str, str, str], FormulaTrace] = field(default_factory=dict)


def _load_issuer(conn: sqlite3.Connection, issuer_id: str) -> Issuer:
    return companies_repo.get_issuer(conn, issuer_id)


def _select_period_revisions(
    conn: sqlite3.Connection, issuer_id: str, mode: str
) -> list[tuple[PeriodRecord, StatementRevision]]:
    periods = sorted(list_periods(conn, issuer_id), key=lambda p: p.period_end)
    grouped: dict[str, list[tuple[PeriodRecord, StatementRevision]]] = {}
    for per in periods:
        revs = sorted(
            list_revisions(conn, issuer_id, period_id=per.id), key=lambda r: r.revision_no
        )
        for rev in revs:
            grouped.setdefault(per.period_end, []).append((per, rev))

    selected: list[tuple[PeriodRecord, StatementRevision]] = []
    for pe in sorted(grouped.keys()):
        items = grouped[pe]
        if mode == "as-reported":
            selected.append(items[0])
        else:
            active = [it for it in items if it[1].status is not RevisionStatus.SUPERSEDED]
            selected.append(active[-1] if active else items[-1])
    return selected


def build_financials_view(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    mode: str = "restated",
    persist_run: bool = True,
) -> FinancialsView:
    issuer = _load_issuer(conn, issuer_id)
    pairs = _select_period_revisions(conn, issuer_id, mode)
    sources = {s.id: s for s in list_source_documents(conn, issuer_id=issuer_id)}

    stale_rows = list_stale_markers(conn, issuer_id=issuer_id)
    stale_reasons = [
        f"{sm.get('reason', 'Upstream statement corrected')} ({sm.get('created_at', '')})"
        for sm in stale_rows
    ]

    bundles: list[PeriodBundle] = []
    facts_by_cell: dict[tuple[str, str], FactRecord] = {}
    for per, rev in pairs:
        facts = tuple(list_facts(conn, rev.id))
        for f in facts:
            if f.account_id:
                facts_by_cell[(f.account_id, per.period_end)] = f
        bundles.append(
            PeriodBundle(
                period=per,
                revision=rev,
                facts=facts,
                stale=bool(stale_reasons),
                stale_reason="; ".join(stale_reasons),
            )
        )

    period_ends = [b.period.period_end for b in bundles]
    revisions = [b.revision for b in bundles]
    currency = (
        bundles[-1].currency
        if bundles and bundles[-1].currency != "MIXED"
        else issuer.reporting_currency
    )

    # Build StatementRows (reported + common-size + YoY)
    statement_rows: list[StatementRow] = []
    statement_traces: dict[tuple[str, str, str], FormulaTrace] = {}

    def fact_node(key: str, account: str, period: PeriodBundle, value: Decimal | None) -> TraceNode:
        f = period.fact_for(account)
        return TraceNode(
            key,
            account,
            value,
            period.currency,
            TraceOperation.OBSERVED,
            source_ids=tuple(
                x
                for x in (f.id if f else None, period.revision.id, f.source_id if f else None)
                if x
            ),
            as_of=period.period.period_end,
            scale=f.scale if f else 1,
            note=f.source_locator if f else "Missing fact",
        )

    for stmt_kind, acct_id, label_en, label_ar, is_total in STATEMENT_ORDER:
        vals: dict[str, Decimal | None] = {}
        states: dict[str, ValueState] = {}
        fids: dict[str, str] = {}
        cs_vals: dict[str, Decimal | None] = {}
        yoy_vals: dict[str, Decimal | None] = {}

        for i, b in enumerate(bundles):
            pe = b.period.period_end
            cell_f = b.fact_for(acct_id)
            dec = b.decimal_for(acct_id)
            vals[pe] = dec
            states[pe] = cell_f.value_state if cell_f is not None else ValueState.MISSING
            if cell_f is not None:
                fids[pe] = cell_f.id

            acct_node = fact_node("amount", acct_id, b, dec)
            statement_traces[(acct_id, pe, "reported")] = build_trace(
                f"FACT.{acct_id}",
                REGISTRY_VERSION,
                MetricStatus.NA
                if dec is None
                else MetricStatus.STALE
                if b.stale
                else MetricStatus.READY,
                dec,
                b.currency,
                "Reported source fact (no calculated formula)",
                (acct_node,),
                as_of=pe,
                dependencies=(b.revision.id,),
                observed=True,
            )
            denom_acct = "total_assets" if stmt_kind == "BS" else "revenue"
            denom = b.decimal_for(denom_acct)
            if dec is not None and denom is not None and denom != 0:
                cs_vals[pe] = ((dec / denom) * Decimal(100)).quantize(Decimal("0.01"))
            else:
                cs_vals[pe] = None
            statement_traces[(acct_id, pe, "common_size")] = build_trace(
                f"FS.CommonSize.{acct_id}",
                REGISTRY_VERSION,
                MetricStatus.NA
                if cs_vals[pe] is None
                else MetricStatus.STALE
                if b.stale
                else MetricStatus.READY,
                cs_vals[pe],
                "percent",
                "amount / denominator × 100; quantize to 0.01 percentage points",
                (acct_node, fact_node("denominator", denom_acct, b, denom)),
                as_of=pe,
                dependencies=(b.revision.id,),
                warnings=("Missing amount or denominator, or zero denominator.",)
                if cs_vals[pe] is None
                else (),
            )
            prior = bundles[i - 1] if i > 0 else None
            pdec = prior.decimal_for(acct_id) if prior else None
            if dec is not None and pdec is not None and pdec > 0:
                yoy_vals[pe] = (((dec - pdec) / pdec) * Decimal(100)).quantize(Decimal("0.01"))
            else:
                yoy_vals[pe] = None
            comparable = (
                prior is not None
                and prior.currency == b.currency
                and prior.period.scope == b.period.scope
                and prior.period.basis == b.period.basis
                and prior.period.period_type == b.period.period_type
            )
            warnings = (
                ("Missing or nonpositive prior amount, or missing current amount.",)
                if yoy_vals[pe] is None
                else (
                    ()
                    if comparable
                    else (
                        "Legacy display comparison may use noncomparable periods; do not treat as verified growth.",
                    )
                )
            )
            statement_traces[(acct_id, pe, "yoy")] = build_trace(
                f"FS.YoY.{acct_id}",
                REGISTRY_VERSION,
                MetricStatus.NA
                if yoy_vals[pe] is None
                else MetricStatus.STALE
                if b.stale or (prior and prior.stale)
                else MetricStatus.READY
                if comparable
                else MetricStatus.QUALIFIED,
                yoy_vals[pe],
                "percent",
                "(amount − prior) / prior × 100; quantize to 0.01 percentage points",
                (
                    acct_node,
                    fact_node("prior", acct_id, prior, pdec)
                    if prior
                    else TraceNode("prior", "Prior", None, b.currency),
                ),
                as_of=pe,
                dependencies=(b.revision.id, *((prior.revision.id,) if prior else ())),
                warnings=warnings,
            )

        statement_rows.append(
            StatementRow(
                account_id=acct_id,
                label_en=label_en,
                label_ar=label_ar,
                statement_kind=stmt_kind,
                is_total=is_total,
                values_by_period=vals,
                states_by_period=states,
                fact_ids_by_period=fids,
                common_size_by_period=cs_vals,
                yoy_by_period=yoy_vals,
            )
        )

    # Compute all 14 metrics per period
    all_metrics: list[MetricResult] = []
    metrics_by_period: dict[str, dict[str, MetricResult]] = {}
    for i, b in enumerate(bundles):
        prior = bundles[i - 1] if i > 0 else None
        per_res = compute_all_metrics(b, prior)
        all_metrics.extend(per_res)
        metrics_by_period[b.period.period_end] = {m.metric_id: m for m in per_res}

    latest_metrics = metrics_by_period[period_ends[-1]] if period_ends else {}

    rev_join = ",".join(r.id for r in revisions)

    def _acct_series(acct: str, name: str) -> ChartSeries:
        pts: list[tuple[str, Decimal | None, str | None]] = []
        for b in bundles:
            f = b.fact_for(acct)
            pts.append((b.period.period_end, b.decimal_for(acct), f.id if f else None))
        return ChartSeries(name=name, unit=currency, points=tuple(pts))

    trend_chart = ChartDataset(
        chart_id="trend_performance",
        title=f"Revenue, EBIT, Net Income & CFO ({currency})",
        unit=currency,
        period_basis=mode,
        dataset_revision=rev_join,
        missing_policy="gap_never_zero",
        series=(
            _acct_series("revenue", "Revenue"),
            _acct_series("ebit", "EBIT"),
            _acct_series("net_income", "Net Income"),
            _acct_series("cfo", "Operating Cash Flow"),
        ),
    )

    def _cs_series(acct: str, name: str) -> ChartSeries:
        row_obj = next((r for r in statement_rows if r.account_id == acct), None)
        pts = tuple(
            (pe, row_obj.common_size_by_period.get(pe) if row_obj else None, acct)
            for pe in period_ends
        )
        return ChartSeries(name=name, unit="%", points=pts)

    common_size_chart = ChartDataset(
        chart_id="common_size_is",
        title="Common-Size Income Statement (% of Revenue)",
        unit="%",
        period_basis=mode,
        dataset_revision=rev_join,
        missing_policy="gap_never_zero",
        series=(
            _cs_series("cogs", "COGS %"),
            _cs_series("opex", "OpEx %"),
            _cs_series("net_income", "Net Margin %"),
        ),
    )

    latest_b = bundles[-1] if bundles else None
    prior_b = bundles[-2] if len(bundles) >= 2 else None
    wc_bridge = compute_working_capital_bridge(latest_b, prior_b) if latest_b else []
    p2c_bridge = compute_profit_to_cash_bridge(latest_b, prior_b) if latest_b else []

    h_payload = json.dumps(
        {
            "issuer": issuer.id,
            "mode": mode,
            "revisions": [r.id for r in revisions],
            "registry": REGISTRY_VERSION,
        },
        sort_keys=True,
    )
    input_hash = hashlib.sha256(h_payload.encode("utf-8")).hexdigest()

    run_id = ""
    if persist_run and revisions:
        run_id = save_calculation_run(
            conn,
            issuer_id=issuer_id,
            revision_ids=[r.id for r in revisions],
            results=all_metrics,
            input_hash=input_hash,
            policy={"mode": mode},
        )

    return FinancialsView(
        issuer=issuer,
        mode=mode,
        run_id=run_id,
        registry_version=REGISTRY_VERSION,
        period_ends=period_ends,
        currency=currency,
        revisions=revisions,
        revision_ids=[r.id for r in revisions],
        stale=bool(stale_reasons),
        stale_reasons=stale_reasons,
        statement_rows=statement_rows,
        facts_by_cell=facts_by_cell,
        metrics=all_metrics,
        metrics_by_period=metrics_by_period,
        latest_metrics=latest_metrics,
        trend_chart=trend_chart,
        common_size_chart=common_size_chart,
        wc_bridge=wc_bridge,
        profit_to_cash_bridge=p2c_bridge,
        sources_by_id=sources,
        input_hash=input_hash,
        statement_traces=statement_traces,
    )
