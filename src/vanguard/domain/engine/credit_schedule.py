"""Loan amortization schedule engine. Decimal only; missing is not zero."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from vanguard.domain.engine.results import MetricStatus

CREDIT_SCHEDULE_VERSION = "1.0.0"
TWO_DP = Decimal("0.01")
TOL = Decimal("0.000001")

Frequency = Literal["annual", "semi-annual", "quarterly", "monthly"]
AmortizationType = Literal[
    "equal_principal", "annuity", "interest_only", "balloon_amortizing", "custom"
]
RoundingMode = Literal["none", "contract_2dp"]

FREQUENCY_M: dict[str, int] = {
    "annual": 1,
    "semi-annual": 2,
    "quarterly": 4,
    "monthly": 12,
}


def _q2(x: Decimal) -> Decimal:
    return x.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _pow1p(i: Decimal, n: int) -> Decimal:
    result = Decimal(1)
    base = Decimal(1) + i
    for _ in range(n):
        result *= base
    return result


@dataclass(frozen=True)
class ScheduleLine:
    period_index: int
    payment_date: str
    opening: Decimal
    periodic_rate: Decimal
    interest: Decimal
    principal: Decimal
    balloon: Decimal
    fees: Decimal
    debt_service: Decimal
    closing: Decimal
    note: str = ""


@dataclass(frozen=True)
class ScheduleResult:
    model_version: str
    status: MetricStatus
    currency: str
    principal: Decimal | None
    lines: tuple[ScheduleLine, ...]
    total_interest: Decimal | None
    total_principal: Decimal | None
    total_debt_service: Decimal | None
    source_or_rationale: str
    warnings: tuple[str, ...] = ()
    input_hash: str = ""
    formula_text: str = (
        "Interest = opening x periodic_rate; "
        "closing = opening - principal - balloon; "
        "debt_service = interest + principal + balloon + fees"
    )

    def final_balance_ok(self) -> bool:
        if not self.lines:
            return False
        return abs(self.lines[-1].closing) <= TOL


@dataclass(frozen=True)
class FacilityTerms:
    principal: Decimal | None
    currency: str
    draw_date: str
    instalments: int | None
    frequency: Frequency
    rate_type: str
    annual_rate: Decimal | None
    rate_basis: str = "nominal_div_m"
    amortization_type: AmortizationType = "equal_principal"
    balloon: Decimal | None = None
    grace_periods: int = 0
    rounding_mode: RoundingMode = "none"
    source_or_rationale: str = ""
    rate_path: tuple[tuple[int, Decimal], ...] = ()
    custom_principal: tuple[tuple[int, Decimal], ...] = ()
    periodic_fee: Decimal | None = None
    upfront_fee: Decimal | None = None


def instalments_per_year(frequency: str) -> int:
    return FREQUENCY_M.get(frequency, 1)


def periodic_rate_from_annual(annual: Decimal, frequency: str) -> Decimal:
    return annual / Decimal(instalments_per_year(frequency))


def _add_periods(d: date, frequency: str, n: int) -> date:
    if frequency == "annual":
        try:
            return date(d.year + n, d.month, d.day)
        except ValueError:
            return date(d.year + n, d.month, 28)
    months = {"semi-annual": 6, "quarterly": 3, "monthly": 1}.get(frequency, 1) * n
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    day = min(d.day, 28 if m == 2 else 30 if m in (4, 6, 9, 11) else 31)
    return date(y, m, day)


def _parse_draw(draw_date: str) -> date | None:
    if not draw_date or len(draw_date) < 10:
        return None
    try:
        return date.fromisoformat(draw_date[:10])
    except ValueError:
        return None


def _annuity_payment(principal: Decimal, i: Decimal, n: int) -> Decimal:
    if n <= 0:
        return Decimal(0)
    if i == 0:
        return principal / Decimal(n)
    factor = _pow1p(i, n)
    return principal * i * factor / (factor - Decimal(1))


def build_schedule(terms: FacilityTerms) -> ScheduleResult:
    warnings: list[str] = []
    src = terms.source_or_rationale
    if terms.principal is None:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.NA,
            terms.currency,
            None,
            (),
            None,
            None,
            None,
            src,
            ("Missing principal -> schedule N/A",),
        )
    if terms.principal <= 0:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.BLOCKED,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Principal must be positive",),
        )
    if terms.instalments is None:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.NA,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Missing number of instalments -> schedule N/A",),
        )
    n = int(terms.instalments)
    if n <= 0:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.BLOCKED,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Instalments must be a positive whole number",),
        )
    if terms.rate_type == "variable" and not terms.rate_path:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.NA,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Variable rate without rate path -> schedule N/A",),
        )
    if terms.annual_rate is None and terms.rate_type == "fixed":
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.NA,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Missing rate -> schedule N/A (entered 0% is a real zero rate)",),
        )
    if terms.annual_rate is not None and terms.annual_rate < 0:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.BLOCKED,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Negative rate -> Blocked",),
        )
    rate_map = {k: v for k, v in terms.rate_path}
    custom_map = {k: v for k, v in terms.custom_principal}
    grace = max(0, int(terms.grace_periods))
    principal_paying = n - grace
    if principal_paying <= 0 and terms.amortization_type not in {
        "interest_only",
        "balloon_amortizing",
    }:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.BLOCKED,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Grace periods leave no principal-paying periods",),
        )
    balloon = terms.balloon if terms.balloon is not None else Decimal(0)
    if terms.amortization_type == "interest_only":
        balloon = terms.principal
    if terms.amortization_type == "balloon_amortizing" and terms.balloon is None:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.NA,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Balloon type without balloon amount -> N/A",),
        )
    if terms.amortization_type == "custom":
        missing = [i for i in range(1, n + 1) if i not in custom_map]
        if missing:
            return ScheduleResult(
                CREDIT_SCHEDULE_VERSION,
                MetricStatus.NA,
                terms.currency,
                terms.principal,
                (),
                None,
                None,
                None,
                src,
                (f"Custom principal missing for periods {missing}",),
            )
    draw = _parse_draw(terms.draw_date)
    if draw is None:
        warnings.append("Missing or invalid draw date; periods numbered only")
    amortizable = terms.principal - (
        balloon if terms.amortization_type == "balloon_amortizing" else Decimal(0)
    )
    if amortizable < 0:
        return ScheduleResult(
            CREDIT_SCHEDULE_VERSION,
            MetricStatus.BLOCKED,
            terms.currency,
            terms.principal,
            (),
            None,
            None,
            None,
            src,
            ("Balloon exceeds principal",),
        )
    eq_prin: Decimal | None = None
    if (
        terms.amortization_type in {"equal_principal", "balloon_amortizing"}
        and principal_paying > 0
    ):
        eq_prin = amortizable / Decimal(principal_paying)
    annuity_a: Decimal | None = None
    if terms.amortization_type == "annuity":
        ar = terms.annual_rate if terms.annual_rate is not None else Decimal(0)
        i0 = periodic_rate_from_annual(ar, terms.frequency)
        annuity_a = _annuity_payment(amortizable, i0, principal_paying)
        if terms.rounding_mode == "contract_2dp":
            annuity_a = _q2(annuity_a)
    contract = terms.rounding_mode == "contract_2dp"
    fee_per = terms.periodic_fee
    fee_shown = fee_per if fee_per is not None else Decimal(0)
    if fee_per is None:
        warnings.append("Periodic fee not entered - shown as blank, not added as 0")
    lines: list[ScheduleLine] = []
    bal = terms.principal
    total_int = Decimal(0)
    total_prin = Decimal(0)
    total_ds = Decimal(0)
    status = MetricStatus.READY
    for k in range(1, n + 1):
        if terms.rate_type == "variable":
            if k not in rate_map:
                return ScheduleResult(
                    CREDIT_SCHEDULE_VERSION,
                    MetricStatus.NA,
                    terms.currency,
                    terms.principal,
                    (),
                    None,
                    None,
                    None,
                    src,
                    (f"Variable rate path missing period {k}",),
                )
            annual_k = rate_map[k]
        else:
            assert terms.annual_rate is not None
            annual_k = terms.annual_rate
        if annual_k < 0:
            return ScheduleResult(
                CREDIT_SCHEDULE_VERSION,
                MetricStatus.BLOCKED,
                terms.currency,
                terms.principal,
                (),
                None,
                None,
                None,
                src,
                (f"Negative rate at period {k}",),
            )
        i = periodic_rate_from_annual(annual_k, terms.frequency)
        opening = bal
        interest = _q2(opening * i) if contract else opening * i
        in_grace = k <= grace
        bal_amt = Decimal(0)
        prin = Decimal(0)
        note = ""
        if terms.amortization_type == "custom":
            prin = custom_map[k]
        elif in_grace:
            prin = Decimal(0)
            note = "grace - interest only"
        elif terms.amortization_type == "interest_only":
            if k == n:
                bal_amt = opening
            else:
                prin = Decimal(0)
        elif terms.amortization_type == "annuity":
            assert annuity_a is not None
            if k < n:
                prin = annuity_a - interest
                if prin < 0:
                    return ScheduleResult(
                        CREDIT_SCHEDULE_VERSION,
                        MetricStatus.BLOCKED,
                        terms.currency,
                        terms.principal,
                        tuple(lines),
                        total_int,
                        total_prin,
                        total_ds,
                        src,
                        (*warnings, f"Negative amortization at period {k}"),
                    )
            else:
                prin = opening
                note = (note + "; " if note else "") + "final instalment adjusted"
        elif terms.amortization_type in {"equal_principal", "balloon_amortizing"}:
            assert eq_prin is not None
            if k < n:
                prin = _q2(eq_prin) if contract else eq_prin
            elif terms.amortization_type == "balloon_amortizing":
                bal_amt = _q2(balloon) if contract else balloon
                prin = opening - bal_amt
            else:
                prin = opening
        else:
            return ScheduleResult(
                CREDIT_SCHEDULE_VERSION,
                MetricStatus.BLOCKED,
                terms.currency,
                terms.principal,
                (),
                None,
                None,
                None,
                src,
                (f"Unknown amortization type {terms.amortization_type}",),
            )
        if prin < 0 or bal_amt < 0:
            return ScheduleResult(
                CREDIT_SCHEDULE_VERSION,
                MetricStatus.BLOCKED,
                terms.currency,
                terms.principal,
                tuple(lines),
                total_int,
                total_prin,
                total_ds,
                src,
                (*warnings, f"Negative principal at period {k}"),
            )
        fees = fee_shown
        debt_service = interest + prin + bal_amt + fees
        closing = opening - prin - bal_amt
        if closing < -TOL:
            return ScheduleResult(
                CREDIT_SCHEDULE_VERSION,
                MetricStatus.BLOCKED,
                terms.currency,
                terms.principal,
                tuple(lines),
                total_int,
                total_prin,
                total_ds,
                src,
                (*warnings, f"Negative closing balance at period {k}"),
            )
        if abs(closing) <= TOL:
            closing = Decimal(0)
        pay_date = (
            _add_periods(draw, terms.frequency, k).isoformat() if draw is not None else f"P{k}"
        )
        lines.append(
            ScheduleLine(
                period_index=k,
                payment_date=pay_date,
                opening=opening,
                periodic_rate=i,
                interest=interest,
                principal=prin,
                balloon=bal_amt,
                fees=fees,
                debt_service=debt_service,
                closing=closing,
                note=note,
            )
        )
        total_int += interest
        total_prin += prin + bal_amt
        total_ds += debt_service
        bal = closing
    if abs(bal) > TOL:
        status = MetricStatus.BLOCKED
        warnings.append(f"Final balance {bal} is not zero")
    elif abs(total_prin - terms.principal) > TOL:
        if contract and abs(total_prin - terms.principal) <= TWO_DP:
            warnings.append("Contract rounding: principal sum differs by <= 0.01")
            if status is MetricStatus.READY:
                status = MetricStatus.QUALIFIED
        else:
            status = MetricStatus.BLOCKED
            warnings.append(
                f"Sum of principal repaid {total_prin} != principal drawn {terms.principal}"
            )
    payload = {
        "principal": str(terms.principal),
        "n": n,
        "rate": str(terms.annual_rate),
        "type": terms.amortization_type,
        "freq": terms.frequency,
        "grace": grace,
        "balloon": str(balloon),
        "rounding": terms.rounding_mode,
    }
    ih = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return ScheduleResult(
        CREDIT_SCHEDULE_VERSION,
        status,
        terms.currency,
        terms.principal,
        tuple(lines),
        total_int,
        total_prin,
        total_ds,
        src,
        tuple(warnings),
        ih,
    )


def demo_hypothetical_facility() -> FacilityTerms:
    return FacilityTerms(
        principal=Decimal(60),
        currency="XTS",
        draw_date="2025-12-31",
        instalments=4,
        frequency="annual",
        rate_type="fixed",
        annual_rate=Decimal("0.10"),
        amortization_type="equal_principal",
        balloon=None,
        grace_periods=0,
        rounding_mode="none",
        source_or_rationale=(
            "Synthetic educational hypothetical loan (Level 06 plan section 5.5); "
            "not a real lending decision"
        ),
    )


def annual_debt_service_by_year(schedule: ScheduleResult) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for line in schedule.lines:
        year = (
            line.payment_date[:4]
            if len(line.payment_date) >= 4 and line.payment_date[0].isdigit()
            else f"P{line.period_index}"
        )
        out[year] = out.get(year, Decimal(0)) + line.debt_service
    return out


def fixture_g022() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1000),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=4,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal(0),
            amortization_type="equal_principal",
            source_or_rationale="G022",
        )
    )


def fixture_g023() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1000),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=2,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal("0.10"),
            amortization_type="equal_principal",
            source_or_rationale="G023",
        )
    )


def fixture_annuity_two_period() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1000),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=2,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal("0.10"),
            amortization_type="annuity",
            source_or_rationale="plan annuity example",
        )
    )


def fixture_balloon() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1000),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=4,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal("0.10"),
            amortization_type="balloon_amortizing",
            balloon=Decimal(200),
            source_or_rationale="plan balloon example",
        )
    )


def fixture_monthly_annuity_rounded() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1200),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=12,
            frequency="monthly",
            rate_type="fixed",
            annual_rate=Decimal("0.12"),
            amortization_type="annuity",
            rounding_mode="contract_2dp",
            source_or_rationale="plan monthly annuity contract rounding",
        )
    )


def fixture_irregular_final() -> ScheduleResult:
    return build_schedule(
        FacilityTerms(
            principal=Decimal(1000),
            currency="XTS",
            draw_date="2025-12-31",
            instalments=3,
            frequency="annual",
            rate_type="fixed",
            annual_rate=Decimal(0),
            amortization_type="equal_principal",
            rounding_mode="contract_2dp",
            source_or_rationale="plan irregular final with rounding",
        )
    )
