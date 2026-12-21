"""Period container and comparability checks. Pure domain."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.amount import ValueState
from vanguard.domain.facts import FactRecord, PeriodRecord, RevisionStatus, StatementRevision


@dataclass(frozen=True)
class PeriodBundle:
    period: PeriodRecord
    revision: StatementRevision
    facts: tuple[FactRecord, ...]
    stale: bool = False
    stale_reason: str = ""

    @property
    def currency(self) -> str:
        currs = {f.currency for f in self.facts if f.currency}
        return next(iter(currs)) if len(currs) == 1 else "MIXED"

    def fact_for(self, account_id: str) -> FactRecord | None:
        for f in self.facts:
            if f.account_id == account_id:
                return f
        return None

    def decimal_for(self, account_id: str) -> Decimal | None:
        f = self.fact_for(account_id)
        if f is None or f.value_text is None:
            return None
        if f.value_state in {ValueState.MISSING, ValueState.NOT_APPLICABLE, ValueState.INVALID}:
            return None
        return Decimal(f.value_text) * Decimal(f.scale)


def check_single_period_eligibility(bundle: PeriodBundle) -> list[str]:
    """Return blocking reasons if this period cannot produce Ready metrics."""
    blocks: list[str] = []
    if bundle.period.period_type.lower() != "annual":
        blocks.append(
            f"Unsupported period_type {bundle.period.period_type!r} in Level 03 (annual only)."
        )
    if bundle.revision.status in {RevisionStatus.DRAFT, RevisionStatus.BLOCKED}:
        blocks.append(
            f"Upstream revision {bundle.revision.revision_no} is {bundle.revision.status.value}; blocks Ready."
        )
    currs = {f.currency for f in bundle.facts if f.currency}
    if len(currs) > 1:
        blocks.append(f"Mixed currencies in period {bundle.period.period_end}: {sorted(currs)}.")
    return blocks


def check_comparative_eligibility(current: PeriodBundle, prior: PeriodBundle | None) -> list[str]:
    """Return blocking reasons if current and prior periods are not comparable."""
    if prior is None:
        return []
    blocks: list[str] = []
    if prior.period.period_type.lower() != current.period.period_type.lower():
        blocks.append("Mismatched period types between current and prior periods.")
    if prior.period.scope != current.period.scope:
        blocks.append(
            f"Mismatched consolidation scope ({current.period.scope} vs {prior.period.scope})."
        )
    if prior.period.basis != current.period.basis:
        blocks.append(
            f"Mismatched accounting basis ({current.period.basis} vs {prior.period.basis})."
        )
    if prior.currency != current.currency:
        blocks.append(f"Mismatched currencies ({current.currency} vs {prior.currency}).")
    if prior.revision.status in {RevisionStatus.DRAFT, RevisionStatus.BLOCKED}:
        blocks.append(
            f"Prior period revision {prior.revision.revision_no} is {prior.revision.status.value}."
        )
    return blocks
