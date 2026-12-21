"""Research authoring contract — owner judgment, never algorithmic investment advice."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from vanguard.domain.engine.market import iso_day

KINDS = ("equity", "bank", "credit", "portfolio", "macro")
VERDICTS = ("No view", "Buy", "Hold", "Sell")
DIRECTIONS = ("For", "Against", "Context")
TEMPLATES = {
    "equity": ("Business & industry", "Accounting quality and trends", "Valuation & scenarios"),
    "bank": ("Business & funding", "Asset quality & capital", "Bank valuation & scenarios"),
    "credit": ("Borrower & facilities", "Repayment & covenants", "Stress and mitigants"),
    "portfolio": ("Mandate & allocation", "Performance & risk", "Reconciliation & constraints"),
    "macro": ("Economic context", "Observation & basis", "Transmission & scenarios"),
}


@dataclass(frozen=True)
class EvidenceRef:
    kind: str
    record_id: str
    direction: str = "Context"
    note: str = ""

    def validate(self) -> None:
        if self.direction not in DIRECTIONS or not self.record_id or len(self.note) > 4000:
            raise ValueError("Invalid evidence selection or note")


@dataclass(frozen=True)
class ThesisInput:
    kind: str
    subject_id: str
    title: str
    author: str
    coverage_date: str
    review_date: str
    thesis: str
    section1: str = ""
    section2: str = ""
    section3: str = ""
    limitations: str = ""
    conclusion: str = ""
    triggers: str = ""
    verdict: str = "No view"
    revision_reason: str = ""
    evidence: tuple[EvidenceRef, ...] = ()

    def validate(self, *, draft: bool) -> None:
        if self.kind not in KINDS or self.verdict not in VERDICTS or not self.subject_id:
            raise ValueError("Choose a supported subject and explicit owner verdict")
        if not self.title.strip() or len(self.title) > 200 or len(self.author) > 120:
            raise ValueError("A title (200 characters max) and bounded author are required")
        day, review = iso_day(self.coverage_date), iso_day(self.review_date)
        if day > date.today() or review < day:
            raise ValueError("Coverage must not be future; review must not precede coverage")
        if len(self.evidence) > 30 or len({(e.kind, e.record_id) for e in self.evidence}) != len(
            self.evidence
        ):
            raise ValueError("Select at most 30 distinct evidence records")
        for e in self.evidence:
            e.validate()
        texts = (
            self.thesis,
            self.section1,
            self.section2,
            self.section3,
            self.limitations,
            self.conclusion,
            self.triggers,
            self.revision_reason,
        )
        if any(len(t) > 12000 for t in texts):
            raise ValueError("Each research field is limited to 12,000 characters")
        if not draft and not all(
            s.strip()
            for s in (self.author, self.thesis, self.conclusion, self.triggers, self.limitations)
        ):
            raise ValueError(
                "Frozen review requires author, thesis, conclusion, limitations and review triggers"
            )
        if not draft and not self.evidence:
            raise ValueError("A frozen review requires selected evidence")
