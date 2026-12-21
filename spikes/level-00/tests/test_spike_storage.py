"""Tests for the Level 00 spike storage: SQLite integrity, Decimal TEXT, snapshot/restore."""

from __future__ import annotations

import json
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import spike_data  # noqa: E402
import spike_storage as st  # noqa: E402


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return spike_data.build_workspace(tmp_path)


def test_foreign_keys_enabled_on_every_connection(db: Path) -> None:
    conn = st.connect(db)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_foreign_key_violation_rejected(db: Path) -> None:
    conn = st.connect(db)
    with pytest.raises(sqlite3.IntegrityError):
        st.insert_fact(
            conn,
            issuer_id="DEMO-CORP",
            account_alias="x",
            period_end="2025-12-31",
            value_text="1",
            value_state="Entered",
            scale=1,
            currency="XTS",
            unit="XTS",
            source_id=999,
            source_locator="B01",
        )
    conn.close()


def test_schema_version_recorded(db: Path) -> None:
    conn = st.connect(db)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == st.SCHEMA_VERSION
    conn.close()


def test_commit_persists_after_reopen(db: Path) -> None:
    conn = st.connect(db)
    before = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    conn.execute("BEGIN")
    st.insert_fact(
        conn,
        issuer_id="DEMO-CORP",
        account_alias="spike_commit",
        period_end="2025-12-31",
        value_text="7",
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
    assert conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0] == before + 1
    conn.close()


def test_forced_rollback_leaves_no_partial_write(db: Path) -> None:
    conn = st.connect(db)
    before = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    conn.execute("BEGIN")
    st.insert_fact(
        conn,
        issuer_id="DEMO-CORP",
        account_alias="spike_rollback_1",
        period_end="2025-12-31",
        value_text="1",
        value_state="Entered",
        scale=1,
        currency="XTS",
        unit="XTS",
        source_id=1,
        source_locator="B01",
    )
    with pytest.raises(sqlite3.IntegrityError):  # forced failure: duplicate unique key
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
    conn.execute("ROLLBACK")
    conn.close()
    conn = st.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0] == before
    assert (
        conn.execute("SELECT COUNT(*) FROM fact WHERE account_alias='spike_rollback_1'").fetchone()[
            0
        ]
        == 0
    )
    conn.close()


@pytest.mark.parametrize(
    "raw",
    ["1471.428571428571", "0.222222222222", "-80", "0", "966.23376623376623376623376623376627"],
)
def test_decimal_text_round_trip_exact(db: Path, raw: str) -> None:
    conn = st.connect(db)
    conn.execute("BEGIN")
    st.insert_fact(
        conn,
        issuer_id="DEMO-CORP",
        account_alias=f"rt_{raw}",
        period_end="2025-12-31",
        value_text=raw,
        value_state="Entered",
        scale=1,
        currency="XTS",
        unit="XTS",
        source_id=1,
        source_locator="B01",
    )
    conn.execute("COMMIT")
    fid = conn.execute("SELECT id FROM fact WHERE account_alias=?", (f"rt_{raw}",)).fetchone()[0]
    got = st.read_decimal(conn, fid)
    assert isinstance(got, Decimal)
    assert got == Decimal(raw)
    assert str(got) == raw
    assert (
        conn.execute("SELECT typeof(value_text) FROM fact WHERE id=?", (fid,)).fetchone()[0]
        == "text"
    )
    conn.close()


def test_float_input_refused() -> None:
    with pytest.raises(st.StorageError):
        st.canonical_decimal_text(0.1)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", ["1e5", "NaN", "Infinity", "abc", "", "01", "1,000"])
def test_invalid_decimal_text_refused(bad: str) -> None:
    with pytest.raises(st.StorageError):
        st.canonical_decimal_text(bad)


def test_missing_is_not_zero_and_zero_is_zero(db: Path) -> None:
    rows = spike_data.load_facts(db)
    missing = [r for r in rows if r.state == "Missing"]
    assert missing, "spike should contain Missing demonstration rows"
    for r in missing:
        assert r.value is None
        assert r.display_value == "Missing"
    zeros = [r for r in rows if r.value == 0]
    assert zeros, "fixture has reported zeros (e.g. dividends 2025)"
    for r in zeros:
        assert r.state != "Missing"
        assert r.display_value == "0"


def test_missing_with_value_rejected_by_constraint(db: Path) -> None:
    conn = st.connect(db)
    with pytest.raises(sqlite3.IntegrityError):
        st.insert_fact(
            conn,
            issuer_id="DEMO-CORP",
            account_alias="bad_missing",
            period_end="2025-12-31",
            value_text="0",
            value_state="Missing",
            scale=1,
            currency="XTS",
            unit="XTS",
            source_id=1,
            source_locator="B01",
        )
    conn.close()


def test_snapshot_and_restore_hash_match(db: Path, tmp_path: Path) -> None:
    conn = st.connect(db)
    snap = st.snapshot(conn, tmp_path / "backup")
    conn.close()
    manifest = json.loads((tmp_path / "backup" / "manifest.json").read_text())
    assert manifest["sha256"] == st.sha256_file(snap)
    restored = st.restore(tmp_path / "backup", tmp_path / "staging")
    assert st.sha256_file(restored) == manifest["sha256"]
    a = sqlite3.connect(str(db)).execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    b = sqlite3.connect(str(restored)).execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    assert a == b


def test_corrupt_snapshot_rejected(db: Path, tmp_path: Path) -> None:
    conn = st.connect(db)
    snap = st.snapshot(conn, tmp_path / "backup")
    conn.close()
    data = bytearray(snap.read_bytes())
    data[200:240] = b"\xff" * 40  # simulate corruption
    snap.write_bytes(bytes(data))
    with pytest.raises(st.StorageError, match="hash mismatch"):
        st.restore(tmp_path / "backup", tmp_path / "staging")
    assert not (tmp_path / "staging" / "restored.sqlite").exists()


def test_truncated_snapshot_rejected(db: Path, tmp_path: Path) -> None:
    conn = st.connect(db)
    snap = st.snapshot(conn, tmp_path / "backup")
    conn.close()
    snap.write_bytes(snap.read_bytes()[:100])
    with pytest.raises(st.StorageError):
        st.restore(tmp_path / "backup", tmp_path / "staging")


def test_missing_manifest_rejected(db: Path, tmp_path: Path) -> None:
    conn = st.connect(db)
    st.snapshot(conn, tmp_path / "backup")
    conn.close()
    (tmp_path / "backup" / "manifest.json").unlink()
    with pytest.raises(st.StorageError, match="manifest missing"):
        st.restore(tmp_path / "backup", tmp_path / "staging")


def test_path_traversal_in_manifest_rejected(db: Path, tmp_path: Path) -> None:
    conn = st.connect(db)
    st.snapshot(conn, tmp_path / "backup")
    conn.close()
    m = json.loads((tmp_path / "backup" / "manifest.json").read_text())
    m["database"] = "../../etc/passwd"
    (tmp_path / "backup" / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(st.StorageError, match="unsafe"):
        st.restore(tmp_path / "backup", tmp_path / "staging")


def test_failed_restore_does_not_touch_original(db: Path, tmp_path: Path) -> None:
    before = st.sha256_file(db)
    conn = st.connect(db)
    snap = st.snapshot(conn, tmp_path / "backup")
    conn.close()
    snap.write_bytes(b"garbage")
    with pytest.raises(st.StorageError):
        st.restore(tmp_path / "backup", tmp_path / "staging")
    assert st.sha256_file(db) == before
