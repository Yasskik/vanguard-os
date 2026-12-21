"""Labelled demo bank loader for the synthetic bank fixture (unchanged file)."""

from __future__ import annotations

import csv
import sqlite3
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path

from vanguard.domain.engine.banking import BankFact
from vanguard.infrastructure.repositories import bank_repo


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def load_synthetic_bank_facts(path: Path) -> list[BankFact]:
    """Read fixtures/synthetic_bank_facts.csv without rewriting it.

    The fixture lacks importer columns (period_type, scope, basis, source_file,
    source_locator); it uses source_note. Currency is kept as printed (XTS).
    """
    facts: list[BankFact] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw = (row.get("value") or "").strip()
            try:
                value: Decimal | None = Decimal(raw) if raw else None
            except InvalidOperation:
                value = None
            state = (row.get("state") or "Entered").strip()
            if state.casefold() in {"missing", "n/a", "na"}:
                value = None
            facts.append(
                BankFact(
                    account_id=(row.get("account_alias") or "").strip(),
                    value=value,
                    currency=(row.get("currency") or "").strip(),
                    period_start=(row.get("period_start") or "").strip(),
                    period_end=(row.get("period_end") or "").strip(),
                    raw_label=(row.get("account_alias") or "").strip(),
                    source_note=(row.get("source_note") or "").strip(),
                    fact_id=_new_id("bf"),
                    scale=int(row.get("scale") or "1"),
                )
            )
    return facts


def seed_demo_bank_facts(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    fixtures_dir: Path,
) -> list[BankFact]:
    """Persist demo bank facts into fact/revision tables via a dedicated path,
    and set bank_profile. Returns the loaded facts. Idempotent per issuer code path
    when facts already exist for bank accounts.
    """
    csv_path = fixtures_dir / "synthetic_bank_facts.csv"
    if not csv_path.is_file():
        return []

    # Already seeded?
    row = conn.execute(
        """
        SELECT COUNT(*) AS n FROM fact f
        JOIN statement_revision sr ON sr.id = f.revision_id
        JOIN period p ON p.id = sr.period_id
        WHERE p.issuer_id = ? AND f.account_id = 'gross_loans'
        """,
        (issuer_id,),
    ).fetchone()
    if row and int(row["n"] if hasattr(row, "keys") else row[0]) > 0:
        bank_repo.upsert_bank_profile(
            conn,
            issuer_id,
            institution_variant="conventional_bank",
            mapping_evidence_note="DEMO-BANK conventional bank; fixture labels match taxonomy ids",
            author="demo",
        )
        return load_synthetic_bank_facts(csv_path)

    facts = load_synthetic_bank_facts(csv_path)
    if not facts:
        return []

    period_start = facts[0].period_start
    period_end = facts[0].period_end
    period_id = _new_id("per")
    conn.execute(
        """
        INSERT INTO period (id, issuer_id, period_start, period_end, period_type, scope, basis)
        VALUES (?, ?, ?, ?, 'annual', 'entity', 'as-reported')
        """,
        (period_id, issuer_id, period_start, period_end),
    )
    rev_id = _new_id("rev")
    conn.execute(
        """
        INSERT INTO statement_revision
            (id, period_id, source_id, revision_no, status, reason, supersedes_id, created_at)
        VALUES (?, ?, NULL, 1, 'Ready', 'Demo bank fixture seed (labelled loader)', NULL, datetime('now'))
        """,
        (rev_id, period_id),
    )

    for f in facts:
        fid = f.fact_id or _new_id("fact")
        conn.execute(
            """
            INSERT INTO fact (
                id, revision_id, account_id, raw_label, value_text, value_state,
                scale, currency, denomination, source_id, source_locator, mapping_version, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'as-reported', NULL, ?, '1.2', ?)
            """,
            (
                fid,
                rev_id,
                f.account_id,
                f.raw_label,
                str(f.value) if f.value is not None else None,
                "Entered" if f.value is not None else "Missing",
                f.scale,
                f.currency,
                f.source_note or "synthetic_bank_facts.csv",
                f.source_note,
            ),
        )

    bank_repo.upsert_bank_profile(
        conn,
        issuer_id,
        institution_variant="conventional_bank",
        mapping_evidence_note=(
            "Partial bank fixture — not full statements. "
            "DEMO-BANK = conventional bank. Currency shown as printed (XTS)."
        ),
        author="demo",
    )
    return facts
