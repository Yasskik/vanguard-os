"""Domain types for Data Desk: Taxonomy, Facts, Revisions, Sources. Pure domain."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from vanguard.domain.amount import ValueState


class RevisionStatus(str, Enum):
    DRAFT = "Draft"
    BLOCKED = "Blocked"
    QUALIFIED = "Qualified"
    READY = "Ready"
    SUPERSEDED = "Superseded"


@dataclass(frozen=True)
class AccountDefinition:
    id: str
    label_en: str
    label_ar: str
    statement_kind: str  # BS | IS | CF | NOTE
    sign_rule: str = "natural"
    taxonomy_version: str = "1.0"


@dataclass(frozen=True)
class SourceDocumentMeta:
    id: str
    sha256: str
    original_name: str
    added_at: str
    size_bytes: int
    media_type: str
    managed_path: str
    issuer_id: str | None = None
    publication_date: str | None = None
    period_label: str | None = None
    language: str = "en"
    source_note: str = ""


@dataclass(frozen=True)
class PeriodRecord:
    id: str
    issuer_id: str
    period_start: str
    period_end: str
    period_type: str
    scope: str
    basis: str


@dataclass(frozen=True)
class StatementRevision:
    id: str
    period_id: str
    source_id: str | None
    revision_no: int
    status: RevisionStatus
    reason: str
    supersedes_id: str | None
    created_at: str


@dataclass(frozen=True)
class FactRecord:
    id: str
    revision_id: str
    account_id: str | None
    raw_label: str
    value_text: str | None
    value_state: ValueState
    scale: int
    currency: str
    denomination: str
    source_id: str | None
    source_locator: str
    mapping_version: str = "1.0"
    notes: str = ""

    @property
    def display_value(self) -> str:
        if self.value_state is ValueState.MISSING or self.value_text is None:
            return "Missing" if self.value_state is ValueState.MISSING else "N/A"
        return self.value_text


@dataclass
class StagedFactRow:
    row_number: int
    issuer_code: str
    period_start: str
    period_end: str
    period_type: str
    scope: str
    basis: str
    raw_label: str
    account_id: str | None
    raw_value: str
    value_text: str | None
    value_state: ValueState
    scale: int
    currency: str
    source_file: str
    source_locator: str
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cached_formula: bool = False


# Starter taxonomy covering corporate and bank pilot accounts
DEFAULT_TAXONOMY: tuple[AccountDefinition, ...] = (
    AccountDefinition("cash", "Cash and cash equivalents", "النقد وما في حكمه", "BS"),
    AccountDefinition("receivables", "Trade receivables", "الذمم المدينة", "BS"),
    AccountDefinition("inventory", "Inventory", "المخزون", "BS"),
    AccountDefinition("current_assets", "Current assets", "الموجودات المتداولة", "BS"),
    AccountDefinition("noncurrent_assets", "Non-current assets", "الموجودات غير المتداولة", "BS"),
    AccountDefinition("total_assets", "Total assets", "إجمالي الموجودات", "BS"),
    AccountDefinition("current_liabilities", "Current liabilities", "المطلوبات المتداولة", "BS"),
    AccountDefinition("noncurrent_debt", "Non-current debt", "الديون طويلة الأجل", "BS"),
    AccountDefinition("total_liabilities", "Total liabilities", "إجمالي المطلوبات", "BS"),
    AccountDefinition("equity", "Total equity", "حقوق الملكية", "BS"),
    AccountDefinition(
        "total_liabilities_and_equity",
        "Total liabilities and equity",
        "إجمالي المطلوبات وحقوق الملكية",
        "BS",
    ),
    AccountDefinition("revenue", "Revenue", "الإيرادات", "IS"),
    AccountDefinition("cost_of_sales", "Cost of sales", "تكلفة المبيعات", "IS"),
    AccountDefinition("gross_profit", "Gross profit", "مجمل الربح", "IS"),
    AccountDefinition("operating_expenses", "Operating expenses", "المصاريف التشغيلية", "IS"),
    AccountDefinition("ebit", "Operating profit (EBIT)", "الربح التشغيلي", "IS"),
    AccountDefinition("interest_expense", "Interest expense", "مصروف الفائدة", "IS"),
    AccountDefinition("taxes", "Income tax expense", "ضريبة الدخل", "IS"),
    AccountDefinition("net_income", "Net income", "صافي الربح", "IS"),
    AccountDefinition("opening_cash", "Opening cash", "النقد الافتتاحي", "CF"),
    AccountDefinition("cfo", "Cash flow from operations", "التدفق النقدي التشغيلي", "CF"),
    AccountDefinition("cfi", "Cash flow from investing", "التدفق النقدي الاستثماري", "CF"),
    AccountDefinition("cff", "Cash flow from financing", "التدفق النقدي التمويلي", "CF"),
    AccountDefinition("other_cash", "Other/FX cash adjustments", "تعديلات نقدية أخرى", "CF"),
    AccountDefinition("closing_cash", "Closing cash", "النقد الختامي", "CF"),
    AccountDefinition("depreciation", "Depreciation & amortization", "الاستهلاك والإطفاء", "NOTE"),
    AccountDefinition("capex", "Capital expenditure", "النفقات الرأسمالية", "NOTE"),
    AccountDefinition("dividends", "Dividends paid", "توزيعات الأرباح", "NOTE"),
    AccountDefinition("shares_outstanding", "Shares outstanding", "الأسهم القائمة", "NOTE"),
    # Bank / financing accounts (Level 05)
    AccountDefinition("gross_loans", "Gross loans", "إجمالي القروض", "BS"),
    AccountDefinition(
        "gross_npl", "Gross non-performing loans", "القروض غير العاملة الإجمالية", "BS"
    ),
    AccountDefinition(
        "specific_provisions_against_npl",
        "Specific provisions against NPL",
        "مخصصات محددة مقابل القروض غير العاملة",
        "BS",
    ),
    AccountDefinition(
        "allowance_for_credit_losses",
        "Allowance for credit losses (total)",
        "مخصص خسائر الائتمان (الإجمالي)",
        "BS",
    ),
    AccountDefinition(
        "net_interest_income",
        "Net interest / financing income",
        "صافي دخل الفائدة / التمويل",
        "IS",
    ),
    AccountDefinition(
        "average_earning_assets",
        "Average earning assets",
        "متوسط الموجودات المدرة للدخل",
        "NOTE",
    ),
    AccountDefinition("customer_deposits", "Customer deposits", "ودائع العملاء", "BS"),
    AccountDefinition(
        "eligible_regulatory_capital",
        "Eligible regulatory capital",
        "رأس المال التنظيمي المؤهل",
        "NOTE",
    ),
    AccountDefinition(
        "risk_weighted_assets",
        "Risk-weighted assets",
        "الموجودات المرجحة بالمخاطر",
        "NOTE",
    ),
    AccountDefinition("tier1_capital", "Tier 1 capital", "رأس المال من الفئة الأولى", "NOTE"),
    AccountDefinition("fee_income", "Fee and commission income", "دخل الرسوم والعمولات", "IS"),
    AccountDefinition("operating_income", "Operating income", "الدخل التشغيلي", "IS"),
    AccountDefinition(
        "average_total_assets",
        "Average total assets",
        "متوسط إجمالي الموجودات",
        "NOTE",
    ),
    AccountDefinition(
        "average_common_equity",
        "Average common equity",
        "متوسط حقوق الملكية العادية",
        "NOTE",
    ),
    AccountDefinition(
        "wholesale_funding", "Wholesale / interbank funding", "التمويل بالجملة / بين البنوك", "BS"
    ),
    AccountDefinition("liquid_assets", "Liquid assets", "الموجودات السائلة", "BS"),
    AccountDefinition(
        "reported_car",
        "Reported capital adequacy ratio",
        "نسبة كفاية رأس المال المفصح عنها",
        "NOTE",
    ),
)
