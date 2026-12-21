"""VANGUARD OS Level 00 spike: load synthetic facts into a temporary SQLite workspace.

DISPOSABLE SPIKE CODE. Synthetic fixtures only.
"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import spike_storage as st

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class FactRow:
    fact_id: int
    account: str
    period_end: str
    value: Decimal | None
    state: str
    unit: str
    scale: int
    source_file: str
    source_locator: str
    source_sha256: str

    @property
    def display_value(self) -> str:
        if self.state == "Missing" or self.value is None:
            return "Missing"
        return format(self.value, "f")


# Spike-only demonstration rows: the source note says facts absent from the small
# report remain missing. These rows are NOT in the fixture file; they are added by
# the spike to show that Missing is displayed as "Missing", never as 0.
SPIKE_MISSING_ROWS = [
    ("DEMO-CORP", "dividends", "2024-12-31", "C01"),
    ("DEMO-CORP", "depreciation", "2024-12-31", "C01 note"),
]


def build_workspace(workdir: Path) -> Path:
    db = workdir / "spike.sqlite"
    conn = st.connect(db)
    st.create_schema(conn)
    src = HERE / "synthetic_corporate_source.md"
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    conn.execute("BEGIN")
    conn.execute("INSERT INTO source_document (file_name, sha256) VALUES (?,?)", (src.name, sha))
    source_id = conn.execute("SELECT id FROM source_document").fetchone()[0]
    with open(HERE / "synthetic_corporate_facts.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            st.insert_fact(
                conn,
                issuer_id=r["issuer_id"],
                account_alias=r["account_alias"],
                period_end=r["period_end"],
                value_text=r["value"],
                value_state=r["state"],
                scale=int(r["scale"]),
                currency=r["currency"],
                unit=r["currency"],
                source_id=source_id,
                source_locator=r["source_locator"],
            )
    for issuer, acct, period, loc in SPIKE_MISSING_ROWS:
        st.insert_fact(
            conn,
            issuer_id=issuer,
            account_alias=acct,
            period_end=period,
            value_text=None,
            value_state="Missing",
            scale=1,
            currency="XTS",
            unit="XTS",
            source_id=source_id,
            source_locator=loc,
        )
    conn.execute("COMMIT")
    conn.close()
    return db


def load_facts(db: Path) -> list[FactRow]:
    conn = st.connect(db)
    rows = conn.execute(
        "SELECT f.id, f.account_alias, f.period_end, f.value_text, f.value_state, f.unit,"
        " f.scale, s.file_name, f.source_locator, s.sha256"
        " FROM fact f JOIN source_document s ON s.id = f.source_id"
        " ORDER BY f.account_alias, f.period_end"
    ).fetchall()
    conn.close()
    out = []
    for fid, acct, per, val, state, unit, scale, sfile, loc, sha in rows:
        out.append(
            FactRow(
                fid,
                acct,
                per,
                None if val is None else Decimal(val),
                state,
                unit,
                scale,
                sfile,
                loc,
                sha,
            )
        )
    return out
