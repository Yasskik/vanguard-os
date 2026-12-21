"""Level 04 integration: schema v4, scenarios, forecast/valuation persistence, snapshot rollback."""

from __future__ import annotations

import shutil
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from vanguard.application.forecast import (
    demo_hand_calc_assumptions,
    ensure_base_scenario,
    revise_scenario,
)
from vanguard.application.valuation import run_corporate_valuation
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.engine.results import MetricStatus
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.migrations import SCHEMA_VERSION, current_user_version, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import forecast_repo
from vanguard.infrastructure.valuation_pdf import write_valuation_snapshot_pdf


@pytest.fixture()
def sample_db(tmp_path: Path) -> Path:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    conn = connect(ws.db_path, create=False)
    try:
        assert current_user_version(conn) == SCHEMA_VERSION == 5
    finally:
        conn.close()
    return ws.db_path


def test_schema_v4_tables(sample_db: Path) -> None:
    conn = connect(sample_db, create=False)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        for t in (
            "scenario",
            "scenario_revision",
            "assumption",
            "financing_event",
            "forecast_run",
            "valuation_input",
            "valuation_run",
            "model_snapshot",
        ):
            assert t in tables
        assert current_user_version(conn) == SCHEMA_VERSION == 5
    finally:
        conn.close()


def test_schema_v4_snapshot_rollback(tmp_path: Path) -> None:
    """Additive v3→v4 migration leaves a .pre-migrate snapshot that restores to v3."""
    db2 = tmp_path / "v3.sqlite"
    from vanguard.infrastructure.migrations import load_migrations

    # Build a v3 database without going through migrate()'s full path to v4
    conn = sqlite3.connect(db2)
    conn.execute("PRAGMA foreign_keys=ON")
    for m in load_migrations():
        if m.version > 3:
            break
        for stmt in m.sql.split(";"):
            s = stmt.strip()
            if s:
                conn.execute(s)
        now = "2026-12-21T00:00:00Z"
        conn.execute(
            "INSERT INTO schema_migration (version, name, checksum, applied_at) VALUES (?,?,?,?)",
            (m.version, m.name, m.checksum, now),
        )
        conn.execute(f"PRAGMA user_version={m.version}")
        conn.commit()
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 3
    conn.close()

    # Upgrade to v4 via migrate (creates .pre-migrate snapshot of v3)
    migrate(db2)
    conn = connect(db2, create=False)
    assert current_user_version(conn) == SCHEMA_VERSION == 5
    conn.close()
    pre = db2.with_suffix(db2.suffix + ".pre-migrate")
    assert pre.exists()

    # Rollback
    shutil.copy2(pre, db2)
    conn = connect(db2, create=False)
    assert current_user_version(conn) == 3
    conn.close()


def _issuer_id(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT id FROM issuer WHERE code = 'DEMO-CORP' LIMIT 1").fetchone()
    if not row:
        row = conn.execute("SELECT id FROM issuer LIMIT 1").fetchone()
    assert row
    return str(row[0])


def test_forecast_hand_calc_persisted(sample_db: Path) -> None:
    conn = connect(sample_db, create=False)
    try:
        issuer = _issuer_id(conn)
        bundle = ensure_base_scenario(
            conn, issuer, assumptions=demo_hand_calc_assumptions(), horizon=5
        )
        assert bundle.result.status in {MetricStatus.READY, MetricStatus.QUALIFIED}
        y0 = bundle.result.years[0]
        assert y0.cash is not None
        assert abs(y0.cash - Decimal("107.619048")) <= Decimal("0.000001")
        assert y0.fcff is not None
        assert abs(y0.fcff - Decimal("24.047619")) <= Decimal("0.000001")
        row = conn.execute(
            "SELECT status, input_hash FROM forecast_run WHERE id = ?",
            (bundle.forecast_run_id,),
        ).fetchone()
        assert row is not None
        assert row[0] == bundle.result.status.value
    finally:
        conn.close()


def test_valuation_run_and_snapshot_pdf(sample_db: Path, tmp_path: Path) -> None:
    conn = connect(sample_db, create=False)
    try:
        issuer = _issuer_id(conn)
        vb = run_corporate_valuation(conn, issuer, use_demo_defaults=True)
        assert vb.result.wacc is not None
        pdf = tmp_path / "val_snap.pdf"
        sha = write_valuation_snapshot_pdf(pdf, vb, title="Test snapshot")
        assert pdf.exists() and pdf.stat().st_size > 1000
        assert len(sha) == 64
        sid = forecast_repo.save_model_snapshot(
            conn,
            kind="valuation",
            run_id=vb.valuation_run_id,
            issuer_id=issuer,
            title="test",
            assumptions={},
            result={},
            pdf_path=str(pdf),
            pdf_sha256=sha,
        )
        conn.commit()
        assert sid.startswith("snap-")
        assert any(c.status is MetricStatus.NA for c in vb.heatmap.cells)
    finally:
        conn.close()


def test_scenario_revision_marks_stale(sample_db: Path) -> None:
    conn = connect(sample_db, create=False)
    try:
        issuer = _issuer_id(conn)
        b1 = ensure_base_scenario(conn, issuer, assumptions=demo_hand_calc_assumptions(), horizon=5)
        run1 = b1.forecast_run_id
        b2 = revise_scenario(
            conn,
            b1.scenario.id,
            issuer,
            assumptions=demo_hand_calc_assumptions(),
            reason="Assumption edit creates new revision",
        )
        assert b2.revision.revision_no == b1.revision.revision_no + 1
        stale = conn.execute(
            "SELECT stale, status FROM forecast_run WHERE id = ?", (run1,)
        ).fetchone()
        assert stale is not None
        assert int(stale[0]) == 1
        assert stale[1] == "Stale"
    finally:
        conn.close()
