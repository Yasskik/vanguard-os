"""Pure Decimal financial reconciliation checks. No plugs, Missing != zero."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.amount import ValueState, canonical_decimal_text
from vanguard.domain.facts import FactRecord, RevisionStatus


@dataclass(frozen=True)
class ReconciliationCheck:
    check_id: str  # e.g. FS.BS, FS.CASH
    status: RevisionStatus  # Ready | Blocked | Draft
    difference: Decimal | None
    tolerance: Decimal
    severity: str  # info | warning | critical
    message: str


def _dec(val: str | Decimal | None) -> Decimal | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return val
    return Decimal(canonical_decimal_text(val))


def check_balance_sheet(
    *,
    assets: str | Decimal | None,
    liabilities: str | Decimal | None,
    equity: str | Decimal | None,
    tolerance: str | Decimal = Decimal("0.01"),
) -> ReconciliationCheck:
    """G001/G002: assets - (liabilities + equity) within absolute tolerance."""
    tol = _dec(tolerance) or Decimal(0)
    a, liab, eq = _dec(assets), _dec(liabilities), _dec(equity)
    if a is None or liab is None or eq is None:
        return ReconciliationCheck(
            check_id="FS.BS",
            status=RevisionStatus.DRAFT,
            difference=None,
            tolerance=tol,
            severity="warning",
            message="Balance sheet incomplete (missing assets, liabilities, or equity).",
        )
    diff = a - (liab + eq)
    if abs(diff) <= tol:
        return ReconciliationCheck(
            check_id="FS.BS",
            status=RevisionStatus.READY,
            difference=diff,
            tolerance=tol,
            severity="info",
            message=f"Balance sheet reconciles (diff={format(diff, 'f')}, tol={format(tol, 'f')}).",
        )
    return ReconciliationCheck(
        check_id="FS.BS",
        status=RevisionStatus.BLOCKED,
        difference=diff,
        tolerance=tol,
        severity="critical",
        message=(
            f"Balance sheet out of balance: assets - (liabilities + equity) = "
            f"{format(diff, 'f')} exceeds tolerance {format(tol, 'f')}. No balancing plug applied."
        ),
    )


def check_cash_flow(
    *,
    opening: str | Decimal | None,
    cfo: str | Decimal | None,
    cfi: str | Decimal | None,
    cff: str | Decimal | None,
    other: str | Decimal | None,
    reported_end: str | Decimal | None,
    tolerance: str | Decimal = Decimal("0.01"),
) -> ReconciliationCheck:
    """G003: opening + cfo + cfi + cff + other - reported_end within absolute tolerance."""
    tol = _dec(tolerance) or Decimal(0)
    vals = [_dec(opening), _dec(cfo), _dec(cfi), _dec(cff), _dec(other), _dec(reported_end)]
    if any(v is None for v in vals):
        return ReconciliationCheck(
            check_id="FS.CASH",
            status=RevisionStatus.DRAFT,
            difference=None,
            tolerance=tol,
            severity="warning",
            message="Cash flow bridge incomplete (missing one or more components).",
        )
    op, o, i, f, oth, end = vals
    assert op is not None and o is not None and i is not None
    assert f is not None and oth is not None and end is not None
    computed = op + o + i + f + oth
    diff = computed - end
    if abs(diff) <= tol:
        return ReconciliationCheck(
            check_id="FS.CASH",
            status=RevisionStatus.READY,
            difference=diff,
            tolerance=tol,
            severity="info",
            message=f"Cash flow reconciles (diff={format(diff, 'f')}, tol={format(tol, 'f')}).",
        )
    return ReconciliationCheck(
        check_id="FS.CASH",
        status=RevisionStatus.BLOCKED,
        difference=diff,
        tolerance=tol,
        severity="critical",
        message=(
            f"Cash flow bridge mismatch: computed {format(computed, 'f')} vs reported "
            f"{format(end, 'f')} (diff={format(diff, 'f')}, tol={format(tol, 'f')})."
        ),
    )


def reconcile_facts(
    facts: list[FactRecord],
    *,
    tolerance: Decimal = Decimal("0.01"),
) -> tuple[RevisionStatus, list[ReconciliationCheck]]:
    """Run balance sheet, cash flow, currency and provenance checks on a revision's facts."""
    checks: list[ReconciliationCheck] = []
    # Check currency consistency
    currencies = {f.currency for f in facts if f.currency}
    if len(currencies) > 1:
        checks.append(
            ReconciliationCheck(
                check_id="FS.CURRENCY",
                status=RevisionStatus.BLOCKED,
                difference=None,
                tolerance=tolerance,
                severity="critical",
                message=f"Mixed currencies in one statement revision: {sorted(currencies)}.",
            )
        )
    # Check provenance
    missing_src = [
        f for f in facts if f.value_state is not ValueState.MISSING and not f.source_locator.strip()
    ]
    if missing_src:
        checks.append(
            ReconciliationCheck(
                check_id="FS.PROVENANCE",
                status=RevisionStatus.BLOCKED,
                difference=None,
                tolerance=tolerance,
                severity="critical",
                message=f"{len(missing_src)} fact(s) lack a source locator.",
            )
        )

    invalid_facts = [f for f in facts if f.value_state is ValueState.INVALID]
    if invalid_facts:
        checks.append(
            ReconciliationCheck(
                check_id="FS.INVALID",
                status=RevisionStatus.BLOCKED,
                difference=None,
                tolerance=tolerance,
                severity="critical",
                message=f"{len(invalid_facts)} fact(s) have Invalid/uncached values.",
            )
        )

    # Index numeric facts by account_id (scaled to units using declared scale)
    by_acct: dict[str, Decimal] = {}
    for f in facts:
        if (
            f.account_id
            and f.value_text is not None
            and f.value_state
            not in {ValueState.MISSING, ValueState.NOT_APPLICABLE, ValueState.INVALID}
        ):
            by_acct[f.account_id] = Decimal(f.value_text) * Decimal(f.scale)

    bs = check_balance_sheet(
        assets=by_acct.get("total_assets"),
        liabilities=by_acct.get("total_liabilities"),
        equity=by_acct.get("equity"),
        tolerance=tolerance,
    )
    checks.append(bs)

    cf = check_cash_flow(
        opening=by_acct.get("opening_cash"),
        cfo=by_acct.get("cfo"),
        cfi=by_acct.get("cfi"),
        cff=by_acct.get("cff"),
        other=by_acct.get("other_cash", Decimal(0)) if "opening_cash" in by_acct else None,
        reported_end=by_acct.get("closing_cash"),
        tolerance=tolerance,
    )
    checks.append(cf)

    if any(c.status is RevisionStatus.BLOCKED for c in checks):
        return RevisionStatus.BLOCKED, checks
    if any(c.status is RevisionStatus.DRAFT for c in checks):
        return RevisionStatus.DRAFT, checks
    return RevisionStatus.READY, checks
