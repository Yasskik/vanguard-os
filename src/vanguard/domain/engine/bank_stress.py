"""Educational bank stress scenarios. Pure domain. Not a supervisory stress test."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.engine.results import MetricStatus

BANK_STRESS_MODEL_VERSION = "1.0.0"
STRESS_LABEL = "Educational scenario — not a supervisory stress test."

# Assumption keys
KEY_LOAN_GROWTH = "loan_growth"
KEY_NII_CHANGE = "nii_change"  # fraction change vs base NII path
KEY_FEE_INCOME = "fee_income"
KEY_OPEX = "operating_expense"
KEY_IMPAIRMENT = "impairment_charge"
KEY_TAX_RATE = "tax_rate"
KEY_PAYOUT = "payout_ratio"
KEY_DEPOSIT_OUTFLOW = "deposit_outflow_rate"
KEY_OPENING_EQUITY = "opening_equity"
KEY_CAPITAL_ACTION = "capital_action"  # signed amount
KEY_MODELLED_RWA = "modelled_rwa"
KEY_ELIGIBLE_CAP_PROJ = "eligible_capital_projected"


@dataclass(frozen=True)
class StressAssumption:
    key: str
    value: Decimal | None
    unit: str
    basis: str
    source_or_rationale: str
    author: str = ""


@dataclass(frozen=True)
class StressBaseFacts:
    """Dated base disclosures used by the one-year projection."""

    net_interest_income: Decimal | None
    customer_deposits: Decimal | None
    gross_loans: Decimal | None
    eligible_capital: Decimal | None
    rwa: Decimal | None
    currency: str
    period_end: str
    source_note: str = ""


@dataclass(frozen=True)
class StressCaseResult:
    case: str  # Base | Adverse | Favorable | Custom
    status: MetricStatus
    currency: str
    net_interest_income: Decimal | None
    fee_income: Decimal | None
    operating_expense: Decimal | None
    impairment_charge: Decimal | None
    pre_tax_profit: Decimal | None
    tax: Decimal | None
    net_income: Decimal | None
    dividends: Decimal | None
    opening_equity: Decimal | None
    capital_action: Decimal | None
    closing_equity: Decimal | None
    roe_avg_equity: Decimal | None
    deposits_opening: Decimal | None
    deposits_closing: Decimal | None
    deposit_outflow: Decimal | None
    car_forecast_status: str  # Ready | Unsupported
    car_forecast: Decimal | None
    equity_proxy_note: str
    not_modeled: tuple[str, ...]
    warnings: tuple[str, ...]
    label: str = STRESS_LABEL
    input_hash: str = ""
    model_version: str = BANK_STRESS_MODEL_VERSION

    def equity_bridge_ok(self) -> bool:
        """Closing = opening + NI − dividends ± capital action (impairment only via NI)."""
        if (
            self.opening_equity is None
            or self.net_income is None
            or self.dividends is None
            or self.closing_equity is None
        ):
            return False
        action = self.capital_action if self.capital_action is not None else Decimal(0)
        expected = self.opening_equity + self.net_income - self.dividends + action
        return abs(expected - self.closing_equity) < Decimal("0.000001")


def _get(assumptions: dict[str, StressAssumption], key: str) -> Decimal | None:
    a = assumptions.get(key)
    return a.value if a else None


def run_bank_stress(
    case: str,
    base: StressBaseFacts,
    assumptions: dict[str, StressAssumption],
) -> StressCaseResult:
    """One projected year. Impairment hits profit once and equity once via RE."""
    warnings: list[str] = []
    not_modeled = (
        "FX losses",
        "fee shock beyond explicit fee assumption",
        "NPL roll-forward (opening + new − write-offs − cures)",
        "multi-year horizon",
    )

    nii_base = base.net_interest_income
    nii_change = _get(assumptions, KEY_NII_CHANGE) or Decimal(0)
    loan_growth = _get(assumptions, KEY_LOAN_GROWTH) or Decimal(0)
    if nii_base is None:
        return StressCaseResult(
            case=case,
            status=MetricStatus.NA,
            currency=base.currency,
            net_interest_income=None,
            fee_income=None,
            operating_expense=None,
            impairment_charge=None,
            pre_tax_profit=None,
            tax=None,
            net_income=None,
            dividends=None,
            opening_equity=None,
            capital_action=None,
            closing_equity=None,
            roe_avg_equity=None,
            deposits_opening=base.customer_deposits,
            deposits_closing=None,
            deposit_outflow=None,
            car_forecast_status="Unsupported",
            car_forecast=None,
            equity_proxy_note="Equity proxy — not a regulatory CAR",
            not_modeled=not_modeled,
            warnings=("Missing base net interest income → stress N/A",),
        )

    # NII path: base × (1 + loan growth) then apply NII change vs that path
    nii = nii_base * (Decimal(1) + loan_growth) * (Decimal(1) + nii_change)

    fee = _get(assumptions, KEY_FEE_INCOME)
    opex = _get(assumptions, KEY_OPEX)
    impairment = _get(assumptions, KEY_IMPAIRMENT)
    tax_rate = _get(assumptions, KEY_TAX_RATE)
    payout = _get(assumptions, KEY_PAYOUT)
    opening_equity = _get(assumptions, KEY_OPENING_EQUITY)
    capital_action = _get(assumptions, KEY_CAPITAL_ACTION) or Decimal(0)
    outflow_rate = _get(assumptions, KEY_DEPOSIT_OUTFLOW) or Decimal(0)

    if fee is None or opex is None or impairment is None:
        warnings.append(
            "Fee, opex or impairment assumption missing — using N/A for dependent lines"
        )
    if tax_rate is None or payout is None or opening_equity is None:
        warnings.append("Tax rate, payout or opening equity missing")

    pre_tax: Decimal | None = None
    if fee is not None and opex is not None and impairment is not None:
        pre_tax = nii + fee - opex - impairment

    tax: Decimal | None = None
    net_income: Decimal | None = None
    if pre_tax is not None and tax_rate is not None:
        taxable = pre_tax if pre_tax > 0 else Decimal(0)
        tax = taxable * tax_rate
        net_income = pre_tax - tax

    dividends: Decimal | None = None
    if net_income is not None and payout is not None:
        dividends = net_income * payout if net_income > 0 else Decimal(0)

    closing_equity: Decimal | None = None
    if opening_equity is not None and net_income is not None and dividends is not None:
        # Impairment affects equity ONLY through net income (retained earnings).
        closing_equity = opening_equity + net_income - dividends + capital_action

    roe: Decimal | None = None
    if net_income is not None and opening_equity is not None and closing_equity is not None:
        avg_eq = (opening_equity + closing_equity) / Decimal(2)
        if avg_eq > 0:
            roe = net_income / avg_eq
        else:
            warnings.append("Average equity not positive → ROE N/A")

    deposits_opening = base.customer_deposits
    deposit_outflow: Decimal | None = None
    deposits_closing: Decimal | None = None
    if deposits_opening is not None:
        deposit_outflow = deposits_opening * outflow_rate
        deposits_closing = deposits_opening - deposit_outflow

    # CAR forecast only with eligible capital AND modelled RWA for the projection year
    modelled_rwa = _get(assumptions, KEY_MODELLED_RWA)
    eligible_proj = _get(assumptions, KEY_ELIGIBLE_CAP_PROJ)
    car_forecast: Decimal | None = None
    if eligible_proj is not None and modelled_rwa is not None and modelled_rwa != 0:
        car_status = "Ready"
        car_forecast = eligible_proj / modelled_rwa
    else:
        car_status = "Unsupported"
        warnings.append(
            "Regulatory CAR forecast unsupported — need eligible capital and modelled RWA"
        )

    status = MetricStatus.READY
    if net_income is None or closing_equity is None:
        status = MetricStatus.QUALIFIED if warnings else MetricStatus.NA
    if warnings and status is MetricStatus.READY:
        status = MetricStatus.QUALIFIED

    payload = {
        "case": case,
        "nii": str(nii),
        "fee": str(fee),
        "opex": str(opex),
        "impairment": str(impairment),
        "tax_rate": str(tax_rate),
        "payout": str(payout),
        "opening_equity": str(opening_equity),
        "outflow": str(outflow_rate),
        "model": BANK_STRESS_MODEL_VERSION,
    }
    input_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    return StressCaseResult(
        case=case,
        status=status,
        currency=base.currency,
        net_interest_income=nii,
        fee_income=fee,
        operating_expense=opex,
        impairment_charge=impairment,
        pre_tax_profit=pre_tax,
        tax=tax,
        net_income=net_income,
        dividends=dividends,
        opening_equity=opening_equity,
        capital_action=capital_action,
        closing_equity=closing_equity,
        roe_avg_equity=roe,
        deposits_opening=deposits_opening,
        deposits_closing=deposits_closing,
        deposit_outflow=deposit_outflow,
        car_forecast_status=car_status,
        car_forecast=car_forecast,
        equity_proxy_note="Equity proxy — not a regulatory CAR",
        not_modeled=not_modeled,
        warnings=tuple(warnings),
        input_hash=input_hash,
    )


def demo_stress_assumptions(case: str) -> dict[str, StressAssumption]:
    """Labelled synthetic educational assumptions from Level 05 plan §5.1."""
    author = "demo"
    rationale = "Synthetic educational assumption (plan §5.1) — not a reported fact"
    common = {
        KEY_FEE_INCOME: StressAssumption(
            KEY_FEE_INCOME, Decimal(10), "currency", "educational", rationale, author
        ),
        KEY_OPEX: StressAssumption(
            KEY_OPEX, Decimal(25), "currency", "educational", rationale, author
        ),
        KEY_TAX_RATE: StressAssumption(
            KEY_TAX_RATE, Decimal("0.20"), "fraction", "educational", rationale, author
        ),
        KEY_PAYOUT: StressAssumption(
            KEY_PAYOUT, Decimal("0.40"), "fraction", "educational", rationale, author
        ),
        KEY_OPENING_EQUITY: StressAssumption(
            KEY_OPENING_EQUITY,
            Decimal(150),
            "currency",
            "educational",
            "Set equal to eligible capital 150 for illustration only — labelled assumption",
            author,
        ),
        KEY_LOAN_GROWTH: StressAssumption(
            KEY_LOAN_GROWTH, Decimal(0), "fraction", "educational", rationale, author
        ),
        KEY_CAPITAL_ACTION: StressAssumption(
            KEY_CAPITAL_ACTION, Decimal(0), "currency", "educational", rationale, author
        ),
    }
    if case == "Base":
        common[KEY_NII_CHANGE] = StressAssumption(
            KEY_NII_CHANGE, Decimal(0), "fraction", "educational", "NIM unchanged", author
        )
        common[KEY_IMPAIRMENT] = StressAssumption(
            KEY_IMPAIRMENT, Decimal(10), "currency", "educational", rationale, author
        )
        common[KEY_DEPOSIT_OUTFLOW] = StressAssumption(
            KEY_DEPOSIT_OUTFLOW, Decimal(0), "fraction", "educational", rationale, author
        )
    elif case == "Adverse":
        common[KEY_NII_CHANGE] = StressAssumption(
            KEY_NII_CHANGE, Decimal("-0.04"), "fraction", "educational", "NII -4%", author
        )
        common[KEY_IMPAIRMENT] = StressAssumption(
            KEY_IMPAIRMENT, Decimal(26), "currency", "educational", "impairment +16 to 26", author
        )
        common[KEY_DEPOSIT_OUTFLOW] = StressAssumption(
            KEY_DEPOSIT_OUTFLOW, Decimal("0.10"), "fraction", "educational", "10% outflow", author
        )
    elif case == "Favorable":
        common[KEY_NII_CHANGE] = StressAssumption(
            KEY_NII_CHANGE, Decimal("0.02"), "fraction", "educational", "NII +2%", author
        )
        common[KEY_IMPAIRMENT] = StressAssumption(
            KEY_IMPAIRMENT, Decimal(8), "currency", "educational", rationale, author
        )
        common[KEY_DEPOSIT_OUTFLOW] = StressAssumption(
            KEY_DEPOSIT_OUTFLOW, Decimal(0), "fraction", "educational", rationale, author
        )
    else:
        common[KEY_NII_CHANGE] = StressAssumption(
            KEY_NII_CHANGE, Decimal(0), "fraction", "educational", rationale, author
        )
        common[KEY_IMPAIRMENT] = StressAssumption(
            KEY_IMPAIRMENT, Decimal(10), "currency", "educational", rationale, author
        )
        common[KEY_DEPOSIT_OUTFLOW] = StressAssumption(
            KEY_DEPOSIT_OUTFLOW, Decimal(0), "fraction", "educational", rationale, author
        )
    return common
