"""Prints the Level 00 spike storage checks as readable output (synthetic data only)."""

from __future__ import annotations

import json
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import spike_data  # noqa: E402
import spike_storage as st  # noqa: E402


def main() -> int:
    work = st.temp_workspace()
    db = spike_data.build_workspace(work)
    print(f"sqlite library version: {sqlite3.sqlite_version}")
    conn = st.connect(db)
    print("PRAGMA foreign_keys =", conn.execute("PRAGMA foreign_keys").fetchone()[0])
    print("PRAGMA user_version =", conn.execute("PRAGMA user_version").fetchone()[0])
    try:
        st.insert_fact(
            conn,
            issuer_id="DEMO-CORP",
            account_alias="fk",
            period_end="2025-12-31",
            value_text="1",
            value_state="Entered",
            scale=1,
            currency="XTS",
            unit="XTS",
            source_id=999,
            source_locator="B01",
        )
        print("foreign key violation: NOT rejected (unexpected)")
    except sqlite3.IntegrityError as e:
        print("foreign key violation rejected:", e)

    before = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    conn.execute("BEGIN")
    st.insert_fact(
        conn,
        issuer_id="DEMO-CORP",
        account_alias="commit_demo",
        period_end="2025-12-31",
        value_text="1471.428571428571",
        value_state="Entered",
        scale=1,
        currency="XTS",
        unit="XTS",
        source_id=1,
        source_locator="B01",
    )
    conn.execute("COMMIT")
    conn.close()
    conn = st.connect(db)
    after = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    print(f"commit: rows before={before}, after reopen={after}")
    fid = conn.execute("SELECT id FROM fact WHERE account_alias='commit_demo'").fetchone()[0]
    stored = conn.execute(
        "SELECT value_text, typeof(value_text) FROM fact WHERE id=?", (fid,)
    ).fetchone()
    got = st.read_decimal(conn, fid)
    print(
        f"decimal round-trip: stored={stored[0]!r} typeof={stored[1]} read={got!r} "
        f"equal={got == Decimal('1471.428571428571')}"
    )

    conn.execute("BEGIN")
    st.insert_fact(
        conn,
        issuer_id="DEMO-CORP",
        account_alias="rollback_demo",
        period_end="2025-12-31",
        value_text="1",
        value_state="Entered",
        scale=1,
        currency="XTS",
        unit="XTS",
        source_id=1,
        source_locator="B01",
    )
    try:
        st.insert_fact(
            conn,
            issuer_id="DEMO-CORP",
            account_alias="cash",
            period_end="2025-12-31",
            value_text="100",
            value_state="Entered",
            scale=1,
            currency="XTS",
            unit="XTS",
            source_id=1,
            source_locator="B01",
        )
    except sqlite3.IntegrityError as e:
        print("forced failure inside transaction:", e)
    conn.execute("ROLLBACK")
    conn.close()
    conn = st.connect(db)
    n = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    left = conn.execute("SELECT COUNT(*) FROM fact WHERE account_alias='rollback_demo'").fetchone()[
        0
    ]
    print(
        f"rollback: rows after reopen={n} (unchanged={n == after}), rollback_demo rows left={left}"
    )

    rows = spike_data.load_facts(db)
    miss = [r for r in rows if r.state == "Missing"]
    zero = [r for r in rows if r.value == 0]
    print(
        "missing rows displayed as:",
        sorted({r.display_value for r in miss}),
        "| reported zero rows displayed as:",
        sorted({r.display_value for r in zero}),
    )

    snap = st.snapshot(conn, work / "backup")
    conn.close()
    manifest = json.loads((work / "backup" / "manifest.json").read_text())
    restored = st.restore(work / "backup", work / "staging")
    print("snapshot sha256 :", manifest["sha256"])
    print(
        "restored sha256 :",
        st.sha256_file(restored),
        "match =",
        st.sha256_file(restored) == manifest["sha256"],
    )
    data = bytearray(snap.read_bytes())
    data[200:240] = b"\xff" * 40
    snap.write_bytes(bytes(data))
    try:
        st.restore(work / "backup", work / "staging_corrupt")
        print("corrupt copy: NOT rejected (unexpected)")
        return 1
    except st.StorageError as e:
        print("corrupt copy rejected:", e)
    print(
        "original db unchanged check: rows =",
        sqlite3.connect(str(db)).execute("SELECT COUNT(*) FROM fact").fetchone()[0],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
