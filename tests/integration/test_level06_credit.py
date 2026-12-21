"""Level 06 integration: schema v6, demo credit, rollback, memo PDF."""

from __future__ import annotations

import shutil
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from PySide6.QtPdf import QPdfDocument

from vanguard.application.credit import build_credit_workspace, persist_credit_run
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.credit_pdf import write_credit_memo_pdf
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.migrations import (
    SCHEMA_VERSION,
    current_user_version,
    load_migrations,
    migrate,
)
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo

TOL = Decimal("0.000001")


@pytest.fixture()
def demo_ws(tmp_path: Path):
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    return open_or_create_workspace(paths, "demo")


def test_schema_v6(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        assert current_user_version(conn) == SCHEMA_VERSION == 10
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        for t in (
            "credit_dossier",
            "credit_facility",
            "credit_fee",
            "credit_rate_path",
            "credit_custom_principal",
            "credit_refinance",
            "credit_adjustment",
            "credit_covenant",
            "credit_run",
            "credit_snapshot",
        ):
            assert t in tables
        # Level 05 tables still present
        assert "bank_snapshot" in tables
    finally:
        conn.close()


def test_schema_v6_snapshot_rollback(tmp_path: Path) -> None:
    db = tmp_path / "v5.sqlite"
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA foreign_keys=ON")
    for m in load_migrations():
        if m.version > 5:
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
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 5
    conn.close()

    migrate(db)
    conn = sqlite3.connect(db)
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == SCHEMA_VERSION
    assert conn.execute("SELECT name FROM sqlite_master WHERE name='credit_dossier'").fetchone()
    conn.close()

    # Rollback via pre-migrate snapshot
    snap = db.with_suffix(db.suffix + ".pre-migrate")
    assert snap.is_file()
    shutil.copy2(snap, db)
    conn = sqlite3.connect(db)
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 5
    assert (
        conn.execute("SELECT name FROM sqlite_master WHERE name='credit_dossier'").fetchone()
        is None
    )
    conn.close()


def test_demo_credit_workspace(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        corp = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
        assert corp is not None
        b = build_credit_workspace(conn, corp.id)
        assert b.available
        assert b.lending_label == "Hypothetical"
        assert b.schedule is not None
        assert [ln.debt_service for ln in b.schedule.lines] == [
            Decimal(21),
            Decimal("19.5"),
            Decimal(18),
            Decimal("16.5"),
        ]
        pc2026 = next(pc for pc in b.coverage if pc.period_label == "2026")
        assert abs(pc2026.dscr.unadjusted_dscr - Decimal("1.458049886621315192743764171")) < TOL
        assert abs(pc2026.dscr.adjusted_dscr - Decimal("1.696145124716553287981859410")) < TOL
        rid = persist_credit_run(conn, b)
        assert rid
        bank = companies_repo.get_issuer_by_code(conn, "DEMO-BANK")
        assert bank is not None
        bb = build_credit_workspace(conn, bank.id)
        assert not bb.available
    finally:
        conn.close()


def test_credit_memo_pdf(demo_ws, tmp_path: Path) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        corp = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
        assert corp is not None
        b = build_credit_workspace(conn, corp.id)
    finally:
        conn.close()
    pdf = tmp_path / "memo.pdf"
    digest = write_credit_memo_pdf(pdf, b, owner_verdict="Educational demo only.")
    assert len(digest) == 64
    assert pdf.is_file() and pdf.stat().st_size > 1000
    doc = QPdfDocument()
    assert doc.load(str(pdf)) == QPdfDocument.Error.None_
    assert doc.pageCount() == 4
    # Text should mention Hypothetical
    # Basic smoke: pages exist; layout test covers positions separately


def test_xlsx_favorable_verdict_metrics_charts(demo_ws, tmp_path: Path) -> None:
    from vanguard.application.credit import (
        export_credit_trace_xlsx,
        memo_preview_text,
    )
    from vanguard.infrastructure.repositories import credit_repo as crepo

    conn = connect(demo_ws.db_path, create=False)
    try:
        corp = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
        assert corp is not None
        # Favorable scales CFADS
        base = build_credit_workspace(conn, corp.id, case_name="Base")
        fav = build_credit_workspace(conn, corp.id, case_name="Favorable")
        custom = build_credit_workspace(
            conn, corp.id, case_name="Custom", custom_cfads_factor=Decimal("1.1")
        )
        assert base.charts is not None
        assert base.borrower_metrics is not None
        assert len(base.charts.loan_balance.categories) == 4
        b2026 = next(pc for pc in base.coverage if pc.period_label == "2026")
        f2026 = next(pc for pc in fav.coverage if pc.period_label == "2026")
        assert f2026.cfads.unadjusted is not None and b2026.cfads.unadjusted is not None
        assert f2026.cfads.unadjusted > b2026.cfads.unadjusted
        c2026 = next(pc for pc in custom.coverage if pc.period_label == "2026")
        assert c2026.cfads.unadjusted is not None
        # Verdict persistence
        assert base.dossier is not None
        crepo.set_owner_verdict(conn, base.dossier.id, "Educational hold — monitor DSCR.")
        conn.commit()
        again = build_credit_workspace(conn, corp.id)
        assert again.dossier is not None
        assert again.dossier.owner_verdict.startswith("Educational hold")
        preview = memo_preview_text(again, owner_verdict=again.dossier.owner_verdict)
        assert "Educational hold" in preview
        assert "1.46x" in preview or "DSCR" in preview
        xlsx = tmp_path / "trace.xlsx"
        export_credit_trace_xlsx(xlsx, again)
        assert xlsx.is_file() and xlsx.stat().st_size > 0
        # owner_verdict column present
        cols = {r[1] for r in conn.execute("PRAGMA table_info(credit_dossier)").fetchall()}
        assert "owner_verdict" in cols
    finally:
        conn.close()


def test_schema_v7_rollback_from_v6(tmp_path: Path) -> None:
    """Additive 0007 applies from v6; pre-migrate snapshot restores v6."""
    db = tmp_path / "v6.sqlite"
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA foreign_keys=ON")
    for m in load_migrations():
        if m.version > 6:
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
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 6
    cols = {r[1] for r in conn.execute("PRAGMA table_info(credit_dossier)").fetchall()}
    assert "owner_verdict" not in cols
    conn.close()

    migrate(db, migrations=[m for m in load_migrations() if m.version <= 7])
    conn = sqlite3.connect(db)
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 7
    cols = {r[1] for r in conn.execute("PRAGMA table_info(credit_dossier)").fetchall()}
    assert "owner_verdict" in cols
    conn.close()

    snap = db.with_suffix(db.suffix + ".pre-migrate")
    assert snap.is_file()
    shutil.copy2(snap, db)
    conn = sqlite3.connect(db)
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 6
    cols = {r[1] for r in conn.execute("PRAGMA table_info(credit_dossier)").fetchall()}
    assert "owner_verdict" not in cols
    conn.close()
