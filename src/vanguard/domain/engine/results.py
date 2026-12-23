"""Typed results, operands, statement rows, and chart datasets. Pure domain."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

from vanguard.domain.amount import ValueState


class MetricStatus(str, Enum):
    READY = "Ready"
    QUALIFIED = "Qualified"
    BLOCKED = "Blocked"
    NA = "N/A"
    STALE = "Stale"


@dataclass(frozen=True)
class Operand:
    name: str
    account_id: str
    fact_id: str | None
    revision_id: str | None
    period_end: str
    value: Decimal | None
    value_state: ValueState
    currency: str
    scale: int
    source_id: str | None
    source_locator: str


@dataclass(frozen=True)
class MetricResult:
    metric_id: str
    formula_version: str
    value: Decimal | None
    unit: str  # currency | x | fraction | percent
    status: MetricStatus
    period_start: str
    period_end: str
    period_type: str
    scope: str
    basis: str
    currency: str
    scale: int
    formula_text: str
    operands: tuple[Operand, ...] = ()
    dependency_revision_ids: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    input_hash: str = ""
    average_denominator: Decimal | None = None

    def substituted_expression(self) -> str:
        """Token-for-token explanation using only authoritative runtime operands.

        No expression evaluation or independent recalculation; any unmatched identifier
        is retained, and the complete named operand list is displayed alongside it.
        """
        mapping = {
            o.name: f"({format(o.value, 'f')})" if o.value is not None else "[N/A]"
            for o in self.operands
        }
        return re.sub(
            r"\b[A-Za-z_][A-Za-z0-9_]*\b",
            lambda m: mapping.get(m.group(0), m.group(0)),
            self.formula_text,
        )

    def explanation(self) -> str:
        lines = [
            f"{self.metric_id} · version {self.formula_version}",
            f"{self.period_start} – {self.period_end} | {self.period_type} | {self.scope} | {self.basis} | {self.currency}",
            f"Formula: {self.formula_text}",
            f"Substituted runtime operands: {self.substituted_expression()}",
            f"Exact authoritative result: {self.value if self.value is not None else 'N/A'} {self.unit}",
            f"Displayed result: {self.format_display()} · {self.status.value}",
            "Operands / source lineage:",
        ]
        lines.extend(
            f"{o.name}: {o.value if o.value is not None else o.value_state.value} {o.currency} (source scale {o.scale}) | "
            f"{o.period_end} | fact {o.fact_id or '—'} | revision {o.revision_id or '—'} | "
            f"source {o.source_id or '—'} | {o.source_locator}"
            for o in self.operands
        )
        lines.extend(self.warnings)
        return "\n".join(lines)

    def format_display(self) -> str:
        if self.value is None:
            return "N/A" if self.status is MetricStatus.NA else self.status.value
        if self.unit == "fraction":
            pct = self.value * Decimal(100)
            return f"{pct:.2f}%"
        if self.unit == "x":
            return f"{self.value:.2f}x"
        return f"{self.value:,.2f} {self.unit}".strip()


@dataclass(frozen=True)
class StatementRow:
    account_id: str
    label_en: str
    label_ar: str
    statement_kind: str  # BS | IS | CF | NOTE
    is_total: bool
    values_by_period: dict[str, Decimal | None]
    states_by_period: dict[str, ValueState]
    fact_ids_by_period: dict[str, str]
    common_size_by_period: dict[str, Decimal | None] = field(default_factory=dict)
    yoy_by_period: dict[str, Decimal | None] = field(default_factory=dict)


@dataclass(frozen=True)
class BridgeStep:
    label: str
    value: Decimal | None
    is_total: bool
    fact_id: str | None = None
    note: str = ""


@dataclass(frozen=True)
class ChartSeries:
    name: str
    unit: str
    points: tuple[
        tuple[str, Decimal | None, str | None], ...
    ]  # (period_label, value, fact_or_metric_id)


@dataclass(frozen=True)
class ChartDataset:
    chart_id: str
    title: str
    unit: str
    period_basis: str
    dataset_revision: str
    missing_policy: str
    series: tuple[ChartSeries, ...] = ()
    bridge_steps: tuple[BridgeStep, ...] = ()
