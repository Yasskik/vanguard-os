"""Integration tests for Level 03: migration v2->v3, mapping v1.1, stale, Academy isolation, Dossier PDF, backup."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

import openpyxl
import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application import academy as academy_svc
from vanguard.application import data_desk as data_desk_svc
from vanguard.application import dossier as dossier_svc
from vanguard.application import financials as financials_svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.amount import ValueState
from vanguard.infrastructure.backup import create_backup, restore_backup
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.migrations import (
    SCHEMA_VERSION,
    current_user_version,
    load_migrations,
    migrate,
)
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.pdf_report import verify_pdf_with_qt
from vanguard.infrastructure.repositories import companies_repo, data_desk_repo


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_migration_v2_to_current_with_snapshot_and_rollback(tmp_path: Path) -> None:
    db_path = tmp_path / "v2.db"
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    # Apply only v1 and v2
    conn.close()
    v2_migs = [m for m in load_migrations() if m.version <= 2]
    migrate(db_path, migrations=v2_migs)
    c1 = connect(db_path, create=False)
    assert current_user_version(c1) == 2
    c1.close()

    # Pre-migration snapshot
    snap_path = tmp_path / "v2.db.bak"
    shutil.copy2(db_path, snap_path)

    # Upgrade to current SCHEMA_VERSION via migrate()
    migrate(db_path)
    c2 = connect(db_path, create=False)
    assert current_user_version(c2) == SCHEMA_VERSION == 5
    tables = {
        r[0] for r in c2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    assert {
        "calculation_run",
        "calculation_result",
        "dossier",
        "dossier_version",
        "academy_progress",
    }.issubset(tables)
    c2.close()

    # Rollback to pre-migration snapshot restores v2 intact
    shutil.copy2(snap_path, db_path)
    c3 = sqlite3.connect(db_path)
    assert current_user_version(c3) == 2
    c3.close()


def test_financials_mapping_v11_stale_academy_isolation_dossier_and_backup(
    tmp_path: Path, qapp: QApplication
) -> None:
    del qapp
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "demo")
    conn = connect(ws.db_path, create=False)

    issuers = companies_repo.list_issuers(conn)
    assert len(issuers) >= 1
    issuer = next(i for i in issuers if i.code == "DEMO-CORP")

    # Mapping v1.1 aliases exist
    amap = data_desk_repo.get_alias_map(conn)
    assert amap["net_income_common"] == "net_income"
    assert amap["tax_expense"] == "taxes"
    assert amap["other_fx_cash_effects"] == "other_cash"
    assert amap["liabilities_plus_equity"] == "total_liabilities_and_equity"

    # Authoritative FinancialsView
    view = financials_svc.build_financials_view(conn, issuer.id, mode="restated")
    assert len(view.period_ends) >= 2
    assert view.latest_metrics["FS.GROSS_MARGIN"].value is not None
    assert view.stale is False

    # Academy progress is strictly isolated from fact table
    fact_count_before = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    from vanguard.domain.academy import get_lesson

    chk, prog = academy_svc.submit_exercise(conn, "FS.ROE", get_lesson("FS.ROE").exercise_expected)
    ok = chk.correct
    assert prog.attempts == 1
    assert ok is True
    prog2 = academy_svc.toggle_bookmark(conn, "FS.ROE")
    assert prog2.bookmarked is True
    fact_count_after = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
    assert fact_count_after == fact_count_before

    # Export immutable A4 PDF Dossier + companion CSV & XLSX
    bundle = dossier_svc.export_dossier_snapshot(
        conn,
        workspace_dir=ws.path,
        view=view,
        title="Test Institutional Dossier",
        author="Yamen Agha",
        coverage_date="2026-12-21",
        thesis="Synthetic demo issuer shows stable margins.",
        limitations="Synthetic demo data only.",
        conclusion="No view maintained.",
        view_label="No view",
    )
    assert bundle.pdf_path.is_file()
    assert bundle.csv_path.is_file()
    assert bundle.xlsx_path.is_file()
    assert bundle.manifest_path.is_file()
    assert not os.access(bundle.pdf_path, os.W_OK)  # Immutable read-only

    # Verify PDF with QtPdf
    pdf_ok, page_count, page1_txt = verify_pdf_with_qt(bundle.pdf_path)
    assert pdf_ok is True
    assert page_count == 3
    assert "VANGUARD OS" in page1_txt
    assert "No view" in page1_txt

    # Verify XLSX companion sheets
    wb = openpyxl.load_workbook(bundle.xlsx_path)
    assert set(wb.sheetnames) == {"Statements", "Ratios", "Sources"}
    wb.close()

    # Verify snapshot hash
    v_ok, _ = dossier_svc.verify_dossier_snapshot(ws.path, bundle.version)
    assert v_ok is True

    # Upstream correction in Data Desk -> creates new revision & marks stale, old PDF hash stays unchanged!
    latest_rev_id = view.revision_ids[-1]
    facts = data_desk_repo.list_facts(conn, latest_rev_id)
    rev_fact = next(f for f in facts if f.account_id == "revenue")
    new_rev, _val = data_desk_svc.create_correction_revision(
        conn,
        original_revision_id=latest_rev_id,
        corrections={rev_fact.id: ("999999", ValueState.ENTERED)},
        reason="Restatement test",
    )
    assert new_rev.id != latest_rev_id
    view_after = financials_svc.build_financials_view(conn, issuer.id, mode="restated")
    assert view_after.stale is True
    assert dossier_svc.has_newer_revisions(conn, issuer.id, bundle.version) is True
    # Old immutable PDF still verifies identically
    v_ok2, _ = dossier_svc.verify_dossier_snapshot(ws.path, bundle.version)
    assert v_ok2 is True

    # Backup & restore includes reports/ PDF and verifies SHA-256
    conn.close()
    import json as _json

    bk_dir = tmp_path / "backups"
    bpath = create_backup(
        ws.db_path, bk_dir, workspace_kind="demo", workspace_id=ws.manifest.workspace_id
    )
    mdata = _json.loads((bpath / "manifest.json").read_text(encoding="utf-8"))
    assert any(k.startswith("reports/") for k in mdata["attachments"])
    restore_dir = tmp_path / "restored"
    restore_backup(bpath, restore_dir)
    assert (restore_dir / bundle.version.pdf_path).is_file()
