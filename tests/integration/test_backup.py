"""Backup/restore with corrupt backup rejected; failed restore leaves DB."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.backup import BackupError, create_backup, restore_backup, sha256_file
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths


@pytest.fixture()
def env(tmp_path: Path) -> tuple[AppPaths, Path]:
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "real")
    return paths, ws.db_path


def test_backup_and_restore_hash_match(env: tuple[AppPaths, Path]) -> None:
    paths, db = env
    conn = connect(db, create=False)
    conn.execute("BEGIN")
    conn.execute("INSERT INTO setting (key, value) VALUES ('x', '1')")
    conn.execute("COMMIT")
    conn.close()
    bak = create_backup(db, paths.backups_dir(), workspace_kind="real", workspace_id="test")
    restored = restore_backup(bak, paths.data_root / "staging")
    assert sha256_file(restored) == sha256_file(bak / "workspace.sqlite")
    conn = connect(restored, create=False)
    assert conn.execute("SELECT value FROM setting WHERE key='x'").fetchone()[0] == "1"
    conn.close()


def test_corrupt_backup_rejected(env: tuple[AppPaths, Path]) -> None:
    paths, db = env
    bak = create_backup(db, paths.backups_dir(), workspace_kind="real", workspace_id="test")
    target = bak / "workspace.sqlite"
    data = bytearray(target.read_bytes())
    data[100:140] = b"\xff" * 40
    target.write_bytes(bytes(data))
    with pytest.raises(BackupError, match="hash mismatch"):
        restore_backup(bak, paths.data_root / "staging")


def test_failed_restore_does_not_replace(env: tuple[AppPaths, Path]) -> None:
    paths, db = env
    before = sha256_file(db)
    bak = create_backup(db, paths.backups_dir(), workspace_kind="real", workspace_id="test")
    (bak / "workspace.sqlite").write_bytes(b"garbage")
    with pytest.raises(BackupError):
        restore_backup(bak, paths.data_root / "staging", target_db=db, switch=True)
    assert sha256_file(db) == before


def test_path_traversal_rejected(env: tuple[AppPaths, Path]) -> None:
    paths, db = env
    bak = create_backup(db, paths.backups_dir(), workspace_kind="real", workspace_id="test")
    man = json.loads((bak / "manifest.json").read_text())
    man["database"] = "../etc/passwd"
    (bak / "manifest.json").write_text(json.dumps(man))
    with pytest.raises(BackupError, match="unsafe"):
        restore_backup(bak, paths.data_root / "staging")


def test_missing_manifest_rejected(env: tuple[AppPaths, Path]) -> None:
    paths, db = env
    bak = create_backup(db, paths.backups_dir(), workspace_kind="real", workspace_id="test")
    (bak / "manifest.json").unlink()
    with pytest.raises(BackupError, match="manifest missing"):
        restore_backup(bak, paths.data_root / "staging")
