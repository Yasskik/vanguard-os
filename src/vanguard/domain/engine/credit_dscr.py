"""CFADS and DSCR engine. Decimal only; missing is not zero; no silent FX."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.engine.results import MetricStatus

CREDIT_DSCR_VERSION = "1.0.0"
TOL = Decimal("0.000001")


@dataclass(frozen=True)
class CfadsInputs:
    cfo: Decimal | None
    interest: Decimal | None
    capex: Decimal | None
    currency: str
    period_label: str
    period_type: str = "annual"
    source: str = "historical"
    maintenance_capex: Decimal | None = None
    maintenance_capex_source: str = ""


@dataclass(frozen=True)
class Adjustment:
    amount: Decimal
    description: str
    source: str
    rationale: str
    recurrence: str  # recurring | one-off
    author: str = ""
    period_label: str = ""

    def is_complete(self) -> bool:
        return bool(self.source.strip()) and bool(self.rationale.strip())


@dataclass(frozen=True)
class CfadsResult:
    metric_id: str
    formula_version: str
    unadjusted: Decimal | None
    adjusted: Decimal | None
    currency: str
    period_label: str
    status: MetricStatus
    build_up: tuple[tuple[str, Decimal | None], ...]
    adjustments_applied: tuple[Adjustment, ...]
    incomplete_adjustments: tuple[Adjustment, ...]
    warnings: tuple[str, ...] = ()
    formula_text: str = "CFADS = CFO + cash interest paid - capex"


@dataclass(frozen=True)
class DscrResult:
    metric_id: str
    formula_version: str
    unadjusted_dscr: Decimal | None
    adjusted_dscr: Decimal | None
    cfads_unadjusted: Decimal | None
    cfads_adjusted: Decimal | None
    debt_service: Decimal | None
    currency: str
    period_label: str
    status: MetricStatus
    periods_match: bool
    warnings: tuple[str, ...] = ()
    formula_text: str = "DSCR = CFADS / scheduled debt service (same period)"


@dataclass(frozen=True)
class CovenantDef:
    name: str
    metric: str
    operator: str
    threshold: Decimal | None
    source: str
    source_date: str


@dataclass(frozen=True)
class CovenantFlag:
    name: str
    status: str  # Met | Breach | Not tested
    actual: Decimal | None
    threshold: Decimal | None
    headroom: Decimal | None
    note: str


def compute_cfads(inputs: CfadsInputs, adjustments: list[Adjustment] | None = None) -> CfadsResult:
    warnings: list[str] = []
    adjustments = adjustments or []
    missing: list[str] = []
    if inputs.cfo is None:
        missing.append("CFO")
    if inputs.interest is None:
        missing.append("interest")
    capex_used = inputs.capex
    capex_label = "capex"
    if inputs.maintenance_capex is not None and inputs.maintenance_capex_source.strip():
        capex_used = inputs.maintenance_capex
        capex_label = "maintenance capex (owner-entered)"
        warnings.append(f"Using {capex_label}: {inputs.maintenance_capex_source}")
    if capex_used is None:
        missing.append("capex")
    if missing:
        return CfadsResult(
            "CREDIT.CFADS",
            CREDIT_DSCR_VERSION,
            None,
            None,
            inputs.currency,
            inputs.period_label,
            MetricStatus.NA,
            (
                ("CFO", inputs.cfo),
                ("+ interest", inputs.interest),
                (f"- {capex_label}", capex_used),
            ),
            (),
            (),
            (f"Missing {', '.join(missing)} -> CFADS N/A",),
        )
    assert inputs.cfo is not None and inputs.interest is not None and capex_used is not None
    unadj = inputs.cfo + inputs.interest - capex_used
    build = (
        ("CFO", inputs.cfo),
        ("+ interest", inputs.interest),
        (f"- {capex_label}", capex_used),
        ("CFADS", unadj),
    )
    applied: list[Adjustment] = []
    incomplete: list[Adjustment] = []
    adj_sum = Decimal(0)
    for a in adjustments:
        if a.period_label and a.period_label != inputs.period_label and a.period_label != "*":
            continue
        if not a.is_complete():
            incomplete.append(a)
            warnings.append(f"Incomplete adjustment skipped: {a.description or '(unnamed)'}")
            continue
        applied.append(a)
        adj_sum += a.amount
        if a.recurrence == "one-off":
            warnings.append(f"one-off — may not recur: {a.description}")
    adjusted = unadj + adj_sum
    return CfadsResult(
        "CREDIT.CFADS",
        CREDIT_DSCR_VERSION,
        unadj,
        adjusted,
        inputs.currency,
        inputs.period_label,
        MetricStatus.READY,
        build,
        tuple(applied),
        tuple(incomplete),
        tuple(warnings),
    )


def compute_dscr(
    cfads: CfadsResult,
    debt_service: Decimal | None,
    *,
    periods_match: bool = True,
    debt_service_missing: bool = False,
    debt_service_currency: str | None = None,
) -> DscrResult:
    warnings: list[str] = list(cfads.warnings)
    cur = cfads.currency
    if debt_service_currency and debt_service_currency != cur:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            cfads.unadjusted,
            cfads.adjusted,
            debt_service,
            cur,
            cfads.period_label,
            MetricStatus.BLOCKED,
            periods_match,
            ("Currency mismatch between CFADS and debt service -> Blocked (no silent FX)",),
        )
    if not periods_match:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            cfads.unadjusted,
            cfads.adjusted,
            debt_service,
            cur,
            cfads.period_label,
            MetricStatus.BLOCKED,
            False,
            (*warnings, "Period mismatch -> Blocked (G021)"),
        )
    if debt_service_missing:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            cfads.unadjusted,
            cfads.adjusted,
            None,
            cur,
            cfads.period_label,
            MetricStatus.NA,
            True,
            (*warnings, "Debt service not entered -> DSCR N/A"),
        )
    if debt_service is None:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            cfads.unadjusted,
            cfads.adjusted,
            None,
            cur,
            cfads.period_label,
            MetricStatus.NA,
            True,
            (*warnings, "Debt service missing -> DSCR N/A"),
        )
    if debt_service == 0:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            cfads.unadjusted,
            cfads.adjusted,
            debt_service,
            cur,
            cfads.period_label,
            MetricStatus.NA,
            True,
            (*warnings, "No scheduled debt service in this period -> DSCR N/A"),
        )
    if cfads.unadjusted is None:
        return DscrResult(
            "CREDIT.DSCR",
            CREDIT_DSCR_VERSION,
            None,
            None,
            None,
            None,
            debt_service,
            cur,
            cfads.period_label,
            cfads.status,
            True,
            tuple(warnings),
        )
    u = cfads.unadjusted / debt_service
    a = (cfads.adjusted / debt_service) if cfads.adjusted is not None else None
    status = MetricStatus.READY
    if cfads.unadjusted < 0:
        warnings.append("Cash flow does not cover debt service (negative CFADS)")
        status = MetricStatus.QUALIFIED
    return DscrResult(
        "CREDIT.DSCR",
        CREDIT_DSCR_VERSION,
        u,
        a,
        cfads.unadjusted,
        cfads.adjusted,
        debt_service,
        cur,
        cfads.period_label,
        status,
        True,
        tuple(warnings),
    )


def evaluate_covenant(covenant: CovenantDef, actual: Decimal | None) -> CovenantFlag:
    if covenant.threshold is None or not covenant.source.strip():
        return CovenantFlag(
            covenant.name,
            "Not tested",
            actual,
            covenant.threshold,
            None,
            "No covenant threshold entered" if covenant.threshold is None else "Missing source",
        )
    if actual is None:
        return CovenantFlag(
            covenant.name,
            "Not tested",
            None,
            covenant.threshold,
            None,
            "Metric N/A — not tested",
        )
    th = covenant.threshold
    op = covenant.operator
    met = False
    if op == ">=":
        met = actual >= th
        headroom = actual - th
    elif op == ">":
        met = actual > th
        headroom = actual - th
    elif op == "<=":
        met = actual <= th
        headroom = th - actual
    elif op == "<":
        met = actual < th
        headroom = th - actual
    elif op == "=":
        met = abs(actual - th) <= TOL
        headroom = actual - th
    else:
        return CovenantFlag(covenant.name, "Not tested", actual, th, None, f"Unknown operator {op}")
    return CovenantFlag(
        covenant.name,
        "Met" if met else "Breach",
        actual,
        th,
        headroom,
        f"Source: {covenant.source}"
        + (f" ({covenant.source_date})" if covenant.source_date else ""),
    )


def g020_dscr() -> DscrResult:
    cf = compute_cfads(
        CfadsInputs(Decimal(100), Decimal(20), Decimal(0), "XTS", "2025", source="G020")
    )
    # Direct CFADS 120 path: override by constructing from known values
    cf = CfadsResult(
        "CREDIT.CFADS",
        CREDIT_DSCR_VERSION,
        Decimal(120),
        Decimal(120),
        "XTS",
        "2025",
        MetricStatus.READY,
        (("CFADS", Decimal(120)),),
        (),
        (),
    )
    return compute_dscr(cf, Decimal(100), periods_match=True)


def g021_dscr() -> DscrResult:
    cf = CfadsResult(
        "CREDIT.CFADS",
        CREDIT_DSCR_VERSION,
        Decimal(120),
        Decimal(120),
        "XTS",
        "2025",
        MetricStatus.READY,
        (("CFADS", Decimal(120)),),
        (),
        (),
    )
    return compute_dscr(cf, Decimal(100), periods_match=False)


def demo_2026_cfads_and_dscr(
    debt_service: Decimal = Decimal(21),
    adjustment: Adjustment | None = None,
) -> tuple[CfadsResult, DscrResult]:
    """Plan section 5.5: CFO 95.619048 + interest 23 - capex 88 = 30.619048."""
    cfo = Decimal("95.61904761904761904761904761")
    interest = Decimal(23)
    capex = Decimal(88)
    adj = [adjustment] if adjustment is not None else []
    cf = compute_cfads(
        CfadsInputs(cfo, interest, capex, "XTS", "2026", source="forecast Base"),
        adj,
    )
    ds = compute_dscr(cf, debt_service, periods_match=True)
    return cf, ds
