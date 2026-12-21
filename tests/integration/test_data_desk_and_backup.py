"""Integration tests for staged CSV/XLSX import, reconciliation, revisions, export, backup, migration."""

from __future__ import annotations

import csv
import sqlite3
import zipfile
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from vanguard.application import companies as companies_svc
from vanguard.application import data_desk as data_desk_svc
from vanguard.application import evidence as evidence_svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.amount import ValueState
from vanguard.domain.facts import RevisionStatus
from vanguard.infrastructure.backup import BackupError, create_backup, restore_backup
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.importers import ImportError_
from vanguard.infrastructure.migrations import SCHEMA_VERSION, current_user_version, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import data_desk_repo

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


def _real_with_corp(tmp_path: Path):
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "real")
    conn = connect(ws.db_path)
    corp = companies_svc.create_company(
        conn,
        code="DEMO-CORP",
        name_en="Cedar Sample Manufacturing",
        sector="Manufacturing",
        initial_exchange="DEMO",
        initial_ticker="CEDR",
    )
    doc = evidence_svc.attach_document(
        conn,
        paths.workspace_documents("real"),
        FIXTURES / "synthetic_corporate_source.md",
        issuer_id=corp.id,
    )
    return paths, ws, conn, corp, doc


def test_staged_csv_import_cancel_commit_correction_inspector_and_export(tmp_path: Path) -> None:
    _paths, ws, conn, corp, doc = _real_with_corp(tmp_path)
    try:
        csv_path = FIXTURES / "synthetic_corporate_facts.csv"
        staged = data_desk_svc.stage_import_file(conn, csv_path)
        assert not staged.file_errors
        assert len(staged.rows) > 0

        # Cancel leaves nothing in DB
        assert data_desk_repo.list_revisions(conn, corp.id) == []

        # Commit atomically
        res = data_desk_svc.commit_staged_import(conn, staged, tolerance=Decimal(0))
        assert len(res.revisions) == 2
        assert all(r.status is RevisionStatus.READY for r in res.revisions)

        # Source Inspector lookup from committed fact
        rev1 = res.revisions[0]
        facts1 = data_desk_repo.list_facts(conn, rev1.id)
        insp = data_desk_svc.inspect_fact_source(conn, ws.path, facts1[0].id)
        assert insp.source is not None
        assert insp.source.sha256 == doc.sha256
        assert insp.hash_verified

        # Material correction creates Rev 2, preserves Rev 1 facts, marks downstream stale
        rev2, checks2 = data_desk_svc.create_correction_revision(
            conn,
            original_revision_id=rev1.id,
            reason="Restated cash after audit note",
            corrections={"total_assets": ("999999", ValueState.VERIFIED)},
            tolerance=Decimal("0.01"),
        )
        assert rev2.revision_no == 2
        assert rev2.status is RevisionStatus.BLOCKED  # Out of balance -> Blocked, no plug!
        assert any(c.check_id == "FS.BS" and c.status is RevisionStatus.BLOCKED for c in checks2)
        assert data_desk_repo.get_revision(conn, rev1.id).status is RevisionStatus.SUPERSEDED
        # Rev 1 facts preserved untouched
        assert len(data_desk_repo.list_facts(conn, rev1.id)) == len(facts1)
        # Downstream stale marker written
        markers = data_desk_repo.list_stale_markers(conn, issuer_id=corp.id)
        assert len(markers) == 1
        assert markers[0]["source_revision_id"] == rev2.id

        # Safe CSV export includes source hash & neutralizes formula injection
        # Add a formula-prefixed raw label fact to test injection guard
        data_desk_repo.insert_fact(
            conn,
            revision_id=rev2.id,
            account_id=None,
            raw_label="=CMD|' /C calc'!A0",
            value_text=None,
            value_state=ValueState.MISSING,
            scale=1,
            currency="USD",
            source_id=doc.id,
            source_locator="note 1",
        )
        conn.commit()
        export_path = tmp_path / "export.csv"
        data_desk_svc.export_revision_csv(conn, rev2.id, export_path)
        rows = list(csv.DictReader(export_path.open(encoding="utf-8")))
        assert any(r["source_sha256"] == doc.sha256 for r in rows)
        assert any(r["raw_label"].startswith("'=CMD") for r in rows)
    finally:
        conn.close()


def test_xlsx_import_formula_flag_zero_vs_missing_and_macro_rejected(tmp_path: Path) -> None:
    _paths, _ws, conn, _corp, _doc = _real_with_corp(tmp_path)
    try:
        xlsx = tmp_path / "stmt.xlsx"
        wb = openpyxl.Workbook()
        ws_xl = wb.active
        assert ws_xl is not None
        headers = [
            "issuer_id",
            "period_start",
            "period_end",
            "period_type",
            "scope",
            "basis",
            "account_alias",
            "value",
            "scale",
            "currency",
            "source_file",
            "source_locator",
            "state",
        ]
        ws_xl.append(headers)
        # Explicit zero row
        ws_xl.append(
            [
                "DEMO-CORP",
                "2024-01-01",
                "2024-12-31",
                "annual",
                "consolidated",
                "as-reported",
                "Other Cash",
                "0",
                1,
                "USD",
                "synthetic_corporate_source.md",
                "p.1",
                "Entered",
            ]
        )
        # Explicit Missing row
        ws_xl.append(
            [
                "DEMO-CORP",
                "2024-01-01",
                "2024-12-31",
                "annual",
                "consolidated",
                "as-reported",
                "Dividends Paid",
                "",
                1,
                "USD",
                "synthetic_corporate_source.md",
                "p.1",
                "Missing",
            ]
        )
        # Formula row (unverified cached result -> must stay Draft, never Ready)
        ws_xl.append(
            [
                "DEMO-CORP",
                "2024-01-01",
                "2024-12-31",
                "annual",
                "consolidated",
                "as-reported",
                "Revenue",
                "=100+200",
                1,
                "USD",
                "synthetic_corporate_source.md",
                "p.1",
                "Entered",
            ]
        )
        wb.save(xlsx)

        staged = data_desk_svc.stage_import_file(conn, xlsx)
        assert staged.rows[0].value_text == "0"
        assert staged.rows[1].value_state is ValueState.MISSING
        assert staged.rows[1].value_text is None
        assert staged.rows[2].cached_formula is True

        res = data_desk_svc.commit_staged_import(conn, staged)
        assert res.revisions[0].status is RevisionStatus.DRAFT  # never Ready with formula/errors

        # Macro XLSX rejected
        macro_xlsx = tmp_path / "macro.xlsx"
        with zipfile.ZipFile(macro_xlsx, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("xl/vbaProject.bin", b"vba")
        with pytest.raises(ImportError_, match="macro"):
            data_desk_svc.stage_import_file(conn, macro_xlsx)
    finally:
        conn.close()


def test_attachment_backup_restore_and_corruption_rejection(tmp_path: Path) -> None:
    paths, ws, conn, _corp, doc = _real_with_corp(tmp_path)
    conn.close()

    bdir = create_backup(
        ws.db_path,
        paths.backups_dir(),
        workspace_kind="real",
        workspace_id=ws.manifest.workspace_id,
    )
    # Restore into a brand new workspace directory
    new_ws_dir = tmp_path / "restored_ws"
    target_db = new_ws_dir / "workspace.sqlite"
    restore_backup(bdir, tmp_path / "staging1", target_db=target_db, switch=True)
    assert target_db.is_file()
    restored_att = new_ws_dir / doc.managed_path
    assert restored_att.is_file()

    # Corrupt attachment byte in backup -> restore must fail
    att_in_backup = bdir / doc.managed_path
    att_in_backup.write_bytes(b"corrupted bytes")
    with pytest.raises(BackupError, match="corrupt"):
        restore_backup(bdir, tmp_path / "staging2")

    # Missing attachment in backup -> restore must fail
    att_in_backup.unlink()
    with pytest.raises(BackupError, match="missing"):
        restore_backup(bdir, tmp_path / "staging3")


def test_migration_v1_to_v2_creates_pre_migration_snapshot(tmp_path: Path) -> None:
    db = tmp_path / "v1.sqlite"
    m1_sql = (
        Path(__file__).resolve().parents[2]
        / "src/vanguard/infrastructure/migrations/0001_initial.sql"
    ).read_text(encoding="utf-8")
    conn = sqlite3.connect(str(db))
    conn.executescript(m1_sql)
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()

    applied = migrate(db)
    assert applied == SCHEMA_VERSION == 4
    c2 = connect(db, create=False)
    try:
        assert current_user_version(c2) == SCHEMA_VERSION == 4
        tables = {
            r[0] for r in c2.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert {"issuer", "security", "statement_revision", "fact", "stale_marker"} <= tables
    finally:
        c2.close()
