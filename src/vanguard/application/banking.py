"""Application services for bank workspace: profile, KPIs, evidence."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from vanguard.application.demo_bank import load_synthetic_bank_facts, seed_demo_bank_facts
from vanguard.domain.engine.banking import (
    BankFact,
    BankMetricResult,
    bank_measures_available,
    compute_bank_kpi_set,
)
from vanguard.infrastructure.repositories import bank_repo, companies_repo


@dataclass(frozen=True)
class BankWorkspaceBundle:
    issuer_id: str
    issuer_code: str
    issuer_name: str
    model_type: str
    available: bool
    unavailable_reason: str
    institution_variant: str
    mapping_note: str
    partial_fixture: bool
    facts: tuple[BankFact, ...]
    kpis: dict[str, BankMetricResult]
    sample_mode: bool


def _dec(text: str | None) -> Decimal | None:
    if text is None or text == "":
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def load_bank_facts_from_db(conn: sqlite3.Connection, issuer_id: str) -> list[BankFact]:
    rows = conn.execute(
        """
        SELECT f.id, f.account_id, f.raw_label, f.value_text, f.value_state, f.scale,
               f.currency, f.notes, f.source_locator, p.period_start, p.period_end
        FROM fact f
        JOIN statement_revision sr ON sr.id = f.revision_id
        JOIN period p ON p.id = sr.period_id
        WHERE p.issuer_id = ?
          AND sr.status IN ('Ready', 'Qualified')
          AND f.account_id IS NOT NULL
        ORDER BY p.period_end, f.account_id
        """,
        (issuer_id,),
    ).fetchall()
    out: list[BankFact] = []
    for r in rows:
        state = str(r["value_state"])
        value = None if state in {"Missing", "NotApplicable"} else _dec(r["value_text"])
        out.append(
            BankFact(
                account_id=str(r["account_id"]),
                value=value,
                currency=str(r["currency"]),
                period_start=str(r["period_start"]),
                period_end=str(r["period_end"]),
                raw_label=str(r["raw_label"]),
                source_note=str(r["notes"] or r["source_locator"] or ""),
                fact_id=str(r["id"]),
                scale=int(r["scale"]),
            )
        )
    return out


def build_bank_workspace(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    sample_mode: bool = False,
    fixtures_dir: Path | None = None,
) -> BankWorkspaceBundle:
    issuer = companies_repo.get_issuer(conn, issuer_id)
    if issuer is None:
        raise ValueError(f"unknown issuer {issuer_id}")

    available, reason = bank_measures_available(issuer.model_type)
    profile = bank_repo.get_bank_profile(conn, issuer_id)
    variant = (
        str(profile["institution_variant"])
        if profile
        else ("conventional_bank" if issuer.model_type == "bank" else issuer.model_type)
    )
    mapping_note = str(profile["mapping_evidence_note"]) if profile else ""

    facts: list[BankFact] = []
    if available:
        facts = load_bank_facts_from_db(conn, issuer_id)
        if not facts and fixtures_dir is not None and issuer.code == "DEMO-BANK":
            facts = seed_demo_bank_facts(conn, issuer_id=issuer_id, fixtures_dir=fixtures_dir)
            conn.commit()
            facts = load_bank_facts_from_db(conn, issuer_id) or list(
                load_synthetic_bank_facts(fixtures_dir / "synthetic_bank_facts.csv")
            )

    fact_map = {f.account_id: f for f in facts}
    kpis = compute_bank_kpi_set(fact_map) if available else {}
    partial = available and len(facts) > 0 and len(facts) < 20

    if variant == "insurance":
        available = False
        reason = "Insurance uses a separate profile — not in Level 05 bank measures."
        kpis = {}

    return BankWorkspaceBundle(
        issuer_id=issuer_id,
        issuer_code=issuer.code or "",
        issuer_name=issuer.legal_name_en,
        model_type=issuer.model_type,
        available=available,
        unavailable_reason=reason,
        institution_variant=variant,
        mapping_note=mapping_note
        or ("Partial bank fixture — not full statements" if partial else ""),
        partial_fixture=partial,
        facts=tuple(facts),
        kpis=kpis,
        sample_mode=sample_mode,
    )
