"""Immutable, inert descriptions of authoritative calculations; never execute formulas."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from decimal import Decimal
from enum import Enum

from vanguard.domain.engine.results import MetricResult, MetricStatus


class TraceOperation(str, Enum):
    OBSERVED = "observed"
    INPUT = "input"
    ASSUMPTION = "assumption"
    INTERMEDIATE = "intermediate"
    RESULT = "result"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class TraceNode:
    id: str
    label: str
    value: Decimal | None
    unit: str
    operation: TraceOperation = TraceOperation.INPUT
    expression: str = ""
    children: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    as_of: str = ""
    scale: int = 1
    note: str = ""

    def __post_init__(self) -> None:
        if not self.id or self.scale <= 0:
            raise ValueError("Invalid trace node")
        if self.value is not None and (
            not isinstance(self.value, Decimal) or not self.value.is_finite()
        ):
            raise ValueError("Trace values must be finite Decimal or absent")


@dataclass(frozen=True)
class FormulaTrace:
    metric: str
    version: str
    status: MetricStatus
    as_of: str
    nodes: tuple[TraceNode, ...]
    root: str
    substitution: str = ""
    dependencies: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    scope: str = ""
    input_hash: str = ""
    complete: bool = True

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for node in self.nodes:
            if node.id in seen or not set(node.children).issubset(seen):
                raise ValueError("Trace nodes must be unique and topologically ordered")
            seen.add(node.id)
        if not self.nodes or self.root != self.nodes[-1].id:
            raise ValueError("Trace must end with the root")
        if self.result.operation not in (
            TraceOperation.RESULT,
            TraceOperation.UNAVAILABLE,
            TraceOperation.OBSERVED,
        ):
            raise ValueError("Invalid trace root operation")

    @property
    def result(self) -> TraceNode:
        return self.nodes[-1]

    def canonical_json(self) -> str:
        # Decimal is represented as a string, never a float.
        return json.dumps(
            asdict(self),
            default=str,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def text(self, displayed: str = "") -> str:
        lines = [
            f"{self.metric} | model/formula {self.version} | {self.status.value}",
            f"As of: {self.as_of or 'Not captured'} | {self.scope}",
            f"Formula: {self.result.expression or 'Not captured'}",
            f"Runtime substitution: {self.substitution or 'See captured operands below'}",
            f"Exact result: {self.result.value if self.result.value is not None else 'N/A'} {self.result.unit}",
            f"Displayed result: {displayed or 'Not supplied'}",
            "Captured operands and intermediates:",
        ]
        for n in self.nodes[:-1]:
            lines.append(
                f"{n.label}: {n.value if n.value is not None else 'N/A'} {n.unit} | "
                f"{n.as_of} | source scale {n.scale} | {n.expression} | "
                f"{', '.join(n.source_ids) or 'No individual source ID'} | {n.note}"
            )
        if not self.complete:
            lines.append(
                "Partial trace: some runtime operands or intermediates were not captured. Do not infer them."
            )
        lines.extend(self.warnings)
        lines.append(f"Dependencies: {', '.join(self.dependencies) or 'Not captured'}")
        lines.append(f"SHA-256: {self.digest}")
        return "\n".join(lines)


def build_trace(
    metric: str,
    version: str,
    status: MetricStatus,
    value: Decimal | None,
    unit: str,
    expression: str,
    inputs: tuple[TraceNode, ...] = (),
    *,
    as_of: str = "",
    scope: str = "",
    substitution: str = "",
    dependencies: tuple[str, ...] = (),
    warnings: tuple[str, ...] = (),
    input_hash: str = "",
    complete: bool = True,
    root_children: tuple[str, ...] | None = None,
    observed: bool = False,
) -> FormulaTrace:
    root = TraceNode(
        "result",
        metric,
        value,
        unit,
        TraceOperation.UNAVAILABLE
        if value is None
        else (TraceOperation.OBSERVED if observed else TraceOperation.RESULT),
        expression,
        root_children if root_children is not None else tuple(n.id for n in inputs),
        as_of=as_of,
    )
    if not substitution:
        # Token substitution is explanatory only; the engine's exact result is never reevaluated.
        mapping = {
            key: f"({format(n.value, 'f')})" if n.value is not None else "[N/A]"
            for n in inputs
            if n.operation is not TraceOperation.UNAVAILABLE
            for key in (n.id, n.label, n.label.replace(" ", "_"))
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)
        }
        candidate = re.sub(
            r"\b[A-Za-z_][A-Za-z0-9_]*\b", lambda m: mapping.get(m.group(0), m.group(0)), expression
        )
        if candidate != expression:
            substitution = candidate
    return FormulaTrace(
        metric,
        version,
        status,
        as_of,
        (*inputs, root),
        root.id,
        substitution,
        dependencies,
        warnings,
        scope,
        input_hash,
        complete,
    )


def metric_trace(m: MetricResult) -> FormulaTrace:
    nodes = tuple(
        TraceNode(
            f"op{i}",
            o.name,
            o.value,
            o.currency,
            TraceOperation.OBSERVED,
            source_ids=tuple(x for x in (o.fact_id, o.revision_id, o.source_id) if x),
            as_of=o.period_end,
            scale=o.scale,
            note=f"{o.account_id} | {o.value_state.value} | {o.source_locator}",
        )
        for i, o in enumerate(m.operands)
    )
    root_children = None
    if m.average_denominator is not None and len(nodes) == 3:
        nodes += (
            TraceNode(
                "average",
                "Average balance",
                m.average_denominator,
                m.currency,
                TraceOperation.INTERMEDIATE,
                "(opening balance + closing balance) / 2",
                ("op1", "op2"),
            ),
        )
        root_children = ("op0", "average")
    return build_trace(
        m.metric_id,
        m.formula_version,
        m.status,
        m.value,
        m.unit,
        m.formula_text,
        nodes,
        as_of=m.period_end,
        scope=f"{m.period_start} – {m.period_end} | {m.scope} | {m.basis}",
        substitution=m.substituted_expression(),
        dependencies=m.dependency_revision_ids,
        warnings=m.warnings,
        input_hash=m.input_hash,
        root_children=root_children,
    )


def inputs_for(values: tuple[tuple[str, Decimal | None], ...], unit: str) -> tuple[TraceNode, ...]:
    return tuple(TraceNode(f"op{i}", name, value, unit) for i, (name, value) in enumerate(values))


def deserialize_trace(payload: str) -> FormulaTrace:
    """Parse inert JSON produced by canonical_json; validate the reconstructed DAG."""
    raw = json.loads(payload)
    nodes = tuple(
        TraceNode(
            id=n["id"],
            label=n["label"],
            value=Decimal(n["value"]) if n["value"] is not None else None,
            unit=n["unit"],
            operation=TraceOperation(n["operation"]),
            expression=n["expression"],
            children=tuple(n["children"]),
            source_ids=tuple(n["source_ids"]),
            as_of=n["as_of"],
            scale=n["scale"],
            note=n["note"],
        )
        for n in raw["nodes"]
    )
    t = FormulaTrace(
        metric=raw["metric"],
        version=raw["version"],
        status=MetricStatus(raw["status"]),
        as_of=raw["as_of"],
        nodes=nodes,
        root=raw["root"],
        substitution=raw["substitution"],
        dependencies=tuple(raw["dependencies"]),
        warnings=tuple(raw["warnings"]),
        scope=raw["scope"],
        input_hash=raw["input_hash"],
        complete=raw["complete"],
    )
    if t.canonical_json() != payload:
        raise ValueError("Noncanonical formula trace")
    return t
