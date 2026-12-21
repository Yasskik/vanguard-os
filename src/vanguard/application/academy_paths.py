"""Study paths mapped to the existing formula registry; read-only company context."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from vanguard.application.academy import open_lesson
from vanguard.domain.engine.market import iso_day
from vanguard.domain.engine.registry import FORMULA_REGISTRY, REGISTRY_VERSION

PATHS = (
    "Accounting foundations",
    "Financial analysis",
    "Financial modeling",
    "Equity valuation",
    "Banking analysis",
    "Credit analysis",
    "Portfolio management",
    "Macroeconomics",
    "Research writing",
)


def path_for(metric_id: str) -> str:
    prefix = metric_id.split(".")[0]
    if metric_id in ("FS.NWC", "FS.OPERATING_NWC"):
        return PATHS[0]
    if prefix == "FS":
        return PATHS[1]
    if metric_id == "CORP.FCFF" or prefix in ("FC", "FORECAST", "FM"):
        return PATHS[2]
    if prefix in ("CORP", "VAL", "DCF", "WACC"):
        return PATHS[3]
    if prefix in ("BK", "BANK", "BV"):
        return PATHS[4]
    if prefix in ("CR", "CREDIT"):
        return PATHS[5]
    if prefix == "PF":
        return PATHS[6]
    if prefix in ("FX", "CPI", "MACRO"):
        return PATHS[7]
    return PATHS[3]  # remaining market valuation/screener metrics


# Original guided, non-numeric transfer exercises. No external curriculum affiliation.
GUIDES = {
    PATHS[0]: (
        "Classify assets, liabilities and equity; verify the accounting equation.",
        "If assets are 180 and liabilities 70, what is equity?",
        "110 — assets less liabilities.",
    ),
    PATHS[1]: (
        "Compare periods with the same reporting basis. Distinguish liquidity from profitability.",
        "Why is high ROE not proof of liquidity?",
        "Net income and equity do not measure cash availability.",
    ),
    PATHS[2]: (
        "Start with reconciled statements. Document every assumption and preserve cash flow links.",
        "Should forecast cash be forced positive with an undisclosed plug?",
        "No. Flag financing needs explicitly.",
    ),
    PATHS[3]: (
        "Compare valuation methods and sensitivity. Do not equate value with executable price.",
        "Why require WACC greater than perpetual growth?",
        "The perpetuity denominator must remain positive.",
    ),
    PATHS[4]: (
        "Inspect funding, asset quality, capital definitions and sector-specific metrics.",
        "Is a corporate current ratio a substitute for bank regulatory liquidity?",
        "No; definitions and entity models differ.",
    ),
    PATHS[5]: (
        "Identify repayment capacity, debt schedule and covenant basis; stress the downside.",
        "Why distinguish raw CFADS from adjustments?",
        "Adjustments must be sourced and separately visible.",
    ),
    PATHS[6]: (
        "Reconcile transactions and dated marks. Separate performance from external flows.",
        "Can a deposit be counted as investment profit?",
        "No. It is an external contribution.",
    ),
    PATHS[7]: (
        "Record observation purpose, release date, unit, FX direction and denomination.",
        "Can a future CPI release be used for a past as-of report?",
        "No; it was unavailable then.",
    ),
    PATHS[8]: (
        "Record thesis, supporting and contradicting sources, assumptions, limits and review triggers.",
        "What should happen when a thesis assumption fails?",
        "Review the thesis and preserve the prior version.",
    ),
}


@dataclass(frozen=True)
class Review:
    confidence: int = 0
    notes: str = ""
    review_date: str = ""


def get_review(conn: sqlite3.Connection, lesson_id: str) -> Review:
    r = conn.execute("SELECT * FROM academy_review WHERE lesson_id=?", (lesson_id,)).fetchone()
    return Review(int(r["confidence"]), r["notes"], r["review_date"]) if r else Review()


def save_review(conn: sqlite3.Connection, lesson_id: str, review: Review) -> None:
    if (
        lesson_id not in FORMULA_REGISTRY
        or not 0 <= review.confidence <= 5
        or len(review.notes) > 8000
    ):
        raise ValueError("Invalid lesson review")
    if review.review_date:
        iso_day(review.review_date)
    conn.execute(
        """INSERT INTO academy_review VALUES (?,?,?,?,?)
                 ON CONFLICT(lesson_id) DO UPDATE SET content_version=excluded.content_version,
                 confidence=excluded.confidence,notes=excluded.notes,review_date=excluded.review_date""",
        (lesson_id, REGISTRY_VERSION, review.confidence, review.notes, review.review_date),
    )
    conn.commit()


def learning_summary(conn: sqlite3.Connection) -> tuple[int, int, int]:
    states = [open_lesson(conn, i).progress for i in FORMULA_REGISTRY]
    correct = sum(s.correct > 0 for s in states)
    due = 0
    today = date.today().isoformat()
    for i in FORMULA_REGISTRY:
        review = get_review(conn, i)
        due += bool(review.review_date and review.review_date <= today)
    return correct, len(states), due
