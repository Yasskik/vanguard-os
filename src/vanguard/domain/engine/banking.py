"""Banking metrics engine: NIM, ROA, ROE, NPL, coverage, CAR, and peers. Pure domain."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.engine.results import MetricStatus

BANK_METRICS_VERSION = "1.0.0"

# Account ids used by bank metrics (taxonomy / demo loader)
ACCT_GROSS_LOANS = "gross_loans"
ACCT_GROSS_NPL = "gross_npl"
ACCT_SPEC_PROV = "specific_provisions_against_npl"
ACCT_NII = "net_interest_income"
ACCT_AVG_EARNING = "average_earning_assets"
ACCT_CUSTOMER_DEPOSITS = "customer_deposits"
ACCT_ELIGIBLE_CAP = "eligible_regulatory_capital"
ACCT_RWA = "risk_weighted_assets"
ACCT_NET_INCOME = "net_income"
ACCT_TOTAL_ASSETS = "total_assets"
ACCT_EQUITY = "equity"
ACCT_FEE_INCOME = "fee_income"
ACCT_OPERATING_INCOME = "operating_income"
ACCT_OPERATING_EXPENSE = "operating_expenses"
ACCT_ALLOWANCE_TOTAL = "allowance_for_credit_losses"
ACCT_AVG_ASSETS = "average_total_assets"
ACCT_AVG_EQUITY = "average_common_equity"
ACCT_TIER1 = "tier1_capital"
ACCT_WHOLESALE = "wholesale_funding"
ACCT_LIQUID_ASSETS = "liquid_assets"


@dataclass(frozen=True)
class BankFact:
    """One bank figure with provenance. Missing value is None, never zero."""

    account_id: str
    value: Decimal | None
    currency: str
    period_start: str
    period_end: str
    raw_label: str
    source_note: str
    fact_id: str | None = None
    scale: int = 1
    unit: str = "currency"


@dataclass(frozen=True)
class BankMetricResult:
    metric_id: str
    value: Decimal | None
    unit: str  # fraction | x | currency | percent
    status: MetricStatus
    formula_text: str
    definition: str
    operands: tuple[tuple[str, Decimal | None, str], ...]  # (name, value, note)
    warnings: tuple[str, ...] = ()
    averaging: str = ""
    annualization: str = ""
    currency: str = ""
    period_end: str = ""
    operand_facts: tuple[tuple[str, BankFact], ...] = ()

    def format_display(self) -> str:
        if self.value is None:
            return "N/A" if self.status is MetricStatus.NA else self.status.value
        if self.unit == "fraction":
            return f"{(self.value * Decimal(100)):.2f}%"
        if self.unit == "x":
            # Display only: rounded to 2 decimals; format_exact() keeps full precision.
            return f"{self.value:.2f}x"
        return f"{self.value:,.2f}"

    def format_exact(self) -> str:
        """Full stored precision, for tooltips and inspectors (display only rounds)."""
        if self.value is None:
            return "N/A" if self.status is MetricStatus.NA else self.status.value
        if self.unit == "fraction":
            return f"{format(self.value * Decimal(100), 'f')}%"
        if self.unit == "x":
            return f"{format(self.value, 'f')}x"
        return format(self.value, "f")


def _dec(x: Decimal | None) -> Decimal | None:
    return x


def _ratio(
    num: Decimal | None,
    den: Decimal | None,
    *,
    missing_msg: str,
    zero_den_msg: str,
) -> tuple[Decimal | None, MetricStatus, tuple[str, ...]]:
    if num is None or den is None:
        return None, MetricStatus.NA, (missing_msg,)
    if den == 0:
        return None, MetricStatus.NA, (zero_den_msg,)
    return num / den, MetricStatus.READY, ()


def compute_npl(
    gross_npl: Decimal | None,
    gross_loans: Decimal | None,
    *,
    denominator_kind: str = "gross",
) -> BankMetricResult:
    """G013: gross NPL / gross comparable loans. Net-loan denominator → Blocked."""
    warnings: list[str] = []
    if denominator_kind != "gross":
        return BankMetricResult(
            metric_id="BANK.NPL",
            value=None,
            unit="fraction",
            status=MetricStatus.BLOCKED,
            formula_text="gross_npl / gross_loans",
            definition="Gross non-performing loans divided by gross comparable loans (same date, same scope).",
            operands=(
                ("gross_npl", gross_npl, ""),
                ("gross_loans", gross_loans, f"denominator_kind={denominator_kind}"),
            ),
            warnings=("Net-loan denominator for NPL is Blocked; use gross comparable loans.",),
        )
    value, status, warns = _ratio(
        gross_npl,
        gross_loans,
        missing_msg="Missing gross NPL or gross loans → NPL N/A",
        zero_den_msg="Gross loans are zero → NPL N/A",
    )
    return BankMetricResult(
        metric_id="BANK.NPL",
        value=value,
        unit="fraction",
        status=status,
        formula_text="gross_npl / gross_loans",
        definition="Gross non-performing loans divided by gross comparable loans (same date, same scope).",
        operands=(("gross_npl", gross_npl, ""), ("gross_loans", gross_loans, "")),
        warnings=tuple(warnings) + warns,
    )


def compute_coverage(
    specific_provisions: Decimal | None,
    gross_npl: Decimal | None,
    *,
    definition_label: str = "specific_provisions_against_npl / gross_npl",
) -> BankMetricResult:
    """G014: specific provisions against NPL / gross NPL."""
    value, status, warns = _ratio(
        specific_provisions,
        gross_npl,
        missing_msg="Missing specific provisions or gross NPL → coverage N/A",
        zero_den_msg="Gross NPL is zero → coverage N/A",
    )
    return BankMetricResult(
        metric_id="BANK.COVERAGE",
        value=value,
        unit="fraction",
        status=status,
        formula_text=definition_label,
        definition=(
            "Specific provisions against NPL divided by gross NPL. "
            "Total-allowance coverage only if labelled as such."
        ),
        operands=(
            ("specific_provisions_against_npl", specific_provisions, ""),
            ("gross_npl", gross_npl, ""),
        ),
        warnings=warns,
    )


def compute_nim(
    net_interest_income: Decimal | None,
    average_earning_assets: Decimal | None,
    *,
    period_type: str = "annual",
    period_length_known: bool = True,
    averaging_note: str = "issuer-disclosed average",
) -> BankMetricResult:
    """G015: annual NII / average earning assets."""
    warnings: list[str] = []
    annualization = "as reported (annual)"
    if period_type != "annual":
        if not period_length_known:
            warnings.append("Interim period length unknown → NIM Qualified")
            annualization = "interim — length unknown; not annualized"
        else:
            annualization = "interim annualized from known period length"
    value, status, warns = _ratio(
        net_interest_income,
        average_earning_assets,
        missing_msg="Missing net interest income or average earning assets → NIM N/A",
        zero_den_msg="Average earning assets are zero → NIM N/A",
    )
    if status is MetricStatus.READY and warnings:
        status = MetricStatus.QUALIFIED
    return BankMetricResult(
        metric_id="BANK.NIM",
        value=value,
        unit="fraction",
        status=status,
        formula_text="net_interest_income / average_earning_assets",
        definition="Net interest (or financing) income divided by average earning assets.",
        operands=(
            ("net_interest_income", net_interest_income, ""),
            ("average_earning_assets", average_earning_assets, averaging_note),
        ),
        warnings=tuple(warnings) + warns,
        averaging=averaging_note,
        annualization=annualization,
    )


def compute_car(
    eligible_capital: Decimal | None,
    rwa: Decimal | None,
    *,
    book_equity: Decimal | None = None,
) -> BankMetricResult:
    """G016 Ready when eligible capital and RWA present; G017 N/A — never use book equity."""
    warnings: list[str] = []
    if eligible_capital is None or rwa is None:
        if book_equity is not None:
            warnings.append(
                "Book equity is not a substitute for eligible regulatory capital; CAR N/A."
            )
        return BankMetricResult(
            metric_id="BANK.CAR",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="eligible_regulatory_capital / risk_weighted_assets",
            definition=(
                "Eligible regulatory capital divided by risk-weighted assets. "
                "Book equity is never substituted."
            ),
            operands=(
                ("eligible_regulatory_capital", eligible_capital, ""),
                ("risk_weighted_assets", rwa, ""),
                ("book_equity", book_equity, "not used for CAR"),
            ),
            warnings=tuple(warnings) + ("Missing RWA or eligible regulatory capital → CAR N/A",),
        )
    value, status, warns = _ratio(
        eligible_capital,
        rwa,
        missing_msg="Missing RWA or eligible capital → CAR N/A",
        zero_den_msg="Risk-weighted assets are zero → CAR N/A",
    )
    return BankMetricResult(
        metric_id="BANK.CAR",
        value=value,
        unit="fraction",
        status=status,
        formula_text="eligible_regulatory_capital / risk_weighted_assets",
        definition=(
            "Eligible regulatory capital divided by risk-weighted assets. "
            "No hardcoded prudential threshold."
        ),
        operands=(
            ("eligible_regulatory_capital", eligible_capital, ""),
            ("risk_weighted_assets", rwa, ""),
        ),
        warnings=warns,
    )


def compute_loan_deposit(
    gross_loans: Decimal | None,
    customer_deposits: Decimal | None,
) -> BankMetricResult:
    """Gross loans / customer deposits (definition shown)."""
    value, status, warns = _ratio(
        gross_loans,
        customer_deposits,
        missing_msg="Missing gross loans or customer deposits → loan/deposit N/A",
        zero_den_msg="Customer deposits are zero → loan/deposit N/A",
    )
    return BankMetricResult(
        metric_id="BANK.LOAN_DEPOSIT",
        value=value,
        unit="x",
        status=status,
        formula_text="gross_loans / customer_deposits",
        definition="Gross loans divided by customer deposits.",
        operands=(
            ("gross_loans", gross_loans, ""),
            ("customer_deposits", customer_deposits, ""),
        ),
        warnings=warns,
    )


def compute_roa(
    net_income: Decimal | None,
    average_total_assets: Decimal | None,
    *,
    averaging_note: str = "",
) -> BankMetricResult:
    """Net income / average total assets. No ending-balance proxy."""
    if average_total_assets is None:
        return BankMetricResult(
            metric_id="BANK.ROA",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="net_income / average_total_assets",
            definition="Net income divided by average total assets.",
            operands=(
                ("net_income", net_income, ""),
                ("average_total_assets", None, "no disclosed or opening/closing average"),
            ),
            warnings=("Missing average total assets → ROA N/A (no ending-balance proxy)",),
            averaging=averaging_note or "N/A",
        )
    value, status, warns = _ratio(
        net_income,
        average_total_assets,
        missing_msg="Missing net income or average assets → ROA N/A",
        zero_den_msg="Average total assets are zero → ROA N/A",
    )
    return BankMetricResult(
        metric_id="BANK.ROA",
        value=value,
        unit="fraction",
        status=status,
        formula_text="net_income / average_total_assets",
        definition="Net income divided by average total assets.",
        operands=(
            ("net_income", net_income, ""),
            ("average_total_assets", average_total_assets, averaging_note),
        ),
        warnings=warns,
        averaging=averaging_note,
    )


def compute_roe(
    net_income: Decimal | None,
    average_common_equity: Decimal | None,
    *,
    averaging_note: str = "",
) -> BankMetricResult:
    """Net income to common / average common equity."""
    if average_common_equity is None:
        return BankMetricResult(
            metric_id="BANK.ROE",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="net_income / average_common_equity",
            definition="Net income attributable to common equity divided by average common equity.",
            operands=(
                ("net_income", net_income, ""),
                ("average_common_equity", None, "missing opening or disclosed average"),
            ),
            warnings=("Missing average common equity → ROE N/A",),
            averaging=averaging_note or "N/A",
        )
    if average_common_equity <= 0:
        return BankMetricResult(
            metric_id="BANK.ROE",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="net_income / average_common_equity",
            definition="Net income attributable to common equity divided by average common equity.",
            operands=(
                ("net_income", net_income, ""),
                ("average_common_equity", average_common_equity, "zero or negative"),
            ),
            warnings=("Zero or negative average equity → ROE N/A",),
            averaging=averaging_note,
        )
    value, status, warns = _ratio(
        net_income,
        average_common_equity,
        missing_msg="Missing net income → ROE N/A",
        zero_den_msg="Average equity is zero → ROE N/A",
    )
    return BankMetricResult(
        metric_id="BANK.ROE",
        value=value,
        unit="fraction",
        status=status,
        formula_text="net_income / average_common_equity",
        definition="Net income attributable to common equity divided by average common equity.",
        operands=(
            ("net_income", net_income, ""),
            ("average_common_equity", average_common_equity, averaging_note),
        ),
        warnings=warns,
        averaging=averaging_note,
    )


def compute_cost_income(
    operating_expenses: Decimal | None,
    operating_income: Decimal | None,
) -> BankMetricResult:
    value, status, warns = _ratio(
        operating_expenses,
        operating_income,
        missing_msg="Missing operating expenses or operating income → cost-to-income N/A",
        zero_den_msg="Operating income is zero → cost-to-income N/A",
    )
    return BankMetricResult(
        metric_id="BANK.COST_INCOME",
        value=value,
        unit="fraction",
        status=status,
        formula_text="operating_expenses / operating_income",
        definition="Operating expenses divided by operating income (issuer definition if recorded).",
        operands=(
            ("operating_expenses", operating_expenses, ""),
            ("operating_income", operating_income, ""),
        ),
        warnings=warns,
    )


def compute_fee_contribution(
    fee_income: Decimal | None,
    operating_income: Decimal | None,
) -> BankMetricResult:
    value, status, warns = _ratio(
        fee_income,
        operating_income,
        missing_msg="Missing fee income or operating income → fee contribution N/A",
        zero_den_msg="Operating income is zero → fee contribution N/A",
    )
    return BankMetricResult(
        metric_id="BANK.FEE_CONTRIBUTION",
        value=value,
        unit="fraction",
        status=status,
        formula_text="fee_income / operating_income",
        definition="Fee income divided by operating income.",
        operands=(("fee_income", fee_income, ""), ("operating_income", operating_income, "")),
        warnings=warns,
    )


def compute_tier1_ratio(
    tier1_capital: Decimal | None,
    rwa: Decimal | None,
) -> BankMetricResult:
    value, status, warns = _ratio(
        tier1_capital,
        rwa,
        missing_msg="Missing Tier 1 capital or RWA → Tier 1 ratio N/A",
        zero_den_msg="RWA is zero → Tier 1 ratio N/A",
    )
    return BankMetricResult(
        metric_id="BANK.TIER1",
        value=value,
        unit="fraction",
        status=status,
        formula_text="tier1_capital / risk_weighted_assets",
        definition="Tier 1 capital divided by risk-weighted assets. No hardcoded threshold.",
        operands=(("tier1_capital", tier1_capital, ""), ("risk_weighted_assets", rwa, "")),
        warnings=warns,
    )


def compute_funding_mix(
    customer_deposits: Decimal | None,
    wholesale: Decimal | None,
    other: Decimal | None,
) -> BankMetricResult:
    """Share of customer deposits in known funding. Missing parts stay N/A, not filled."""
    parts = [customer_deposits, wholesale, other]
    if all(p is None for p in parts):
        return BankMetricResult(
            metric_id="BANK.FUNDING_MIX",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="customer_deposits / (customer_deposits + wholesale + other)",
            definition="Customer deposits as a share of disclosed funding components.",
            operands=(
                ("customer_deposits", customer_deposits, ""),
                ("wholesale_funding", wholesale, ""),
                ("other_funding", other, ""),
            ),
            warnings=("No funding components disclosed → funding mix N/A",),
        )
    known = [p for p in parts if p is not None]
    total = sum(known, Decimal(0))
    if total == 0 or customer_deposits is None:
        return BankMetricResult(
            metric_id="BANK.FUNDING_MIX",
            value=None,
            unit="fraction",
            status=MetricStatus.NA,
            formula_text="customer_deposits / known_funding",
            definition="Customer deposits as a share of disclosed funding components.",
            operands=(
                ("customer_deposits", customer_deposits, ""),
                ("wholesale_funding", wholesale, "missing parts not filled"),
                ("other_funding", other, "missing parts not filled"),
            ),
            warnings=("Incomplete funding disclosure → funding mix N/A or partial",),
        )
    missing = any(p is None for p in parts)
    status = MetricStatus.QUALIFIED if missing else MetricStatus.READY
    warnings = (
        ("Some funding components missing — mix uses disclosed parts only",) if missing else ()
    )
    return BankMetricResult(
        metric_id="BANK.FUNDING_MIX",
        value=customer_deposits / total,
        unit="fraction",
        status=status,
        formula_text="customer_deposits / known_funding",
        definition="Customer deposits as a share of disclosed funding components.",
        operands=(
            ("customer_deposits", customer_deposits, ""),
            ("wholesale_funding", wholesale, "missing parts not filled"),
            ("other_funding", other, "missing parts not filled"),
            ("known_funding_total", total, ""),
        ),
        warnings=warnings,
    )


def compute_liquidity(
    liquid_assets: Decimal | None,
    customer_deposits: Decimal | None,
) -> BankMetricResult:
    value, status, warns = _ratio(
        liquid_assets,
        customer_deposits,
        missing_msg="Missing liquid assets or deposits → liquidity N/A",
        zero_den_msg="Customer deposits are zero → liquidity N/A",
    )
    return BankMetricResult(
        metric_id="BANK.LIQUIDITY",
        value=value,
        unit="x",
        status=status,
        formula_text="liquid_assets / customer_deposits",
        definition="Liquid assets divided by customer deposits (simple liquidity proxy).",
        operands=(
            ("liquid_assets", liquid_assets, ""),
            ("customer_deposits", customer_deposits, ""),
        ),
        warnings=warns,
    )


def facts_by_account(facts: Mapping[str, BankFact]) -> Mapping[str, BankFact]:
    return facts


def compute_bank_kpi_set(facts: Mapping[str, BankFact]) -> dict[str, BankMetricResult]:
    """Compute the Banking KPI strip and related ratios from a fact map keyed by account_id."""

    def v(aid: str) -> Decimal | None:
        f = facts.get(aid)
        return f.value if f else None

    def cur() -> str:
        for f in facts.values():
            if f.currency:
                return f.currency
        return ""

    def pend() -> str:
        for f in facts.values():
            if f.period_end:
                return f.period_end
        return ""

    results = {
        "BANK.NIM": compute_nim(v(ACCT_NII), v(ACCT_AVG_EARNING)),
        "BANK.NPL": compute_npl(v(ACCT_GROSS_NPL), v(ACCT_GROSS_LOANS)),
        "BANK.COVERAGE": compute_coverage(v(ACCT_SPEC_PROV), v(ACCT_GROSS_NPL)),
        "BANK.LOAN_DEPOSIT": compute_loan_deposit(v(ACCT_GROSS_LOANS), v(ACCT_CUSTOMER_DEPOSITS)),
        "BANK.CAR": compute_car(v(ACCT_ELIGIBLE_CAP), v(ACCT_RWA), book_equity=v(ACCT_EQUITY)),
        "BANK.ROA": compute_roa(v(ACCT_NET_INCOME), v(ACCT_AVG_ASSETS)),
        "BANK.ROE": compute_roe(v(ACCT_NET_INCOME), v(ACCT_AVG_EQUITY)),
        "BANK.COST_INCOME": compute_cost_income(
            v(ACCT_OPERATING_EXPENSE), v(ACCT_OPERATING_INCOME)
        ),
        "BANK.FEE_CONTRIBUTION": compute_fee_contribution(
            v(ACCT_FEE_INCOME), v(ACCT_OPERATING_INCOME)
        ),
        "BANK.TIER1": compute_tier1_ratio(v(ACCT_TIER1), v(ACCT_RWA)),
        "BANK.FUNDING_MIX": compute_funding_mix(v(ACCT_CUSTOMER_DEPOSITS), v(ACCT_WHOLESALE), None),
        "BANK.LIQUIDITY": compute_liquidity(v(ACCT_LIQUID_ASSETS), v(ACCT_CUSTOMER_DEPOSITS)),
    }
    # Attach currency / period for display
    out: dict[str, BankMetricResult] = {}
    for k, r in results.items():
        out[k] = BankMetricResult(
            metric_id=r.metric_id,
            value=r.value,
            unit=r.unit,
            status=r.status,
            formula_text=r.formula_text,
            definition=r.definition,
            operands=r.operands,
            warnings=r.warnings,
            averaging=r.averaging,
            annualization=r.annualization,
            currency=cur(),
            period_end=pend(),
            operand_facts=tuple(
                (name, facts[aid])
                for name, _, _ in r.operands
                if (aid := ("equity" if name == "book_equity" else name)) in facts
            ),
        )
    return out


def bank_measures_available(model_type: str) -> tuple[bool, str]:
    """Whether bank-only KPIs apply. Insurance is a separate profile."""
    mt = model_type.strip().casefold()
    if mt == "bank":
        return True, ""
    if mt == "insurance":
        return False, "Insurance uses a separate profile — not in Level 05 bank measures."
    return False, f"Bank measures are only available for banks (issuer model type: {model_type})."


def islamic_mapping_status(
    raw_label: str,
    mapped_account: str | None,
    *,
    has_mapping_evidence: bool,
) -> tuple[str | None, MetricStatus, str]:
    """Map Islamic/participation labels only with recorded evidence."""
    if mapped_account and has_mapping_evidence:
        return mapped_account, MetricStatus.READY, "Mapped with recorded evidence"
    if mapped_account and not has_mapping_evidence:
        return None, MetricStatus.NA, "no mapping evidence"
    return None, MetricStatus.NA, f"Unmapped Islamic/participation label: {raw_label}"
