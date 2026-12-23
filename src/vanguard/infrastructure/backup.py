"""Consistent, validated SQLite snapshots and fresh-directory restore."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vanguard import __version__
from vanguard.infrastructure.db import connect, foreign_key_violations, integrity_ok
from vanguard.infrastructure.manifest import WorkspaceManifest, write_manifest
from vanguard.infrastructure.migrations import SCHEMA_VERSION, current_user_version

MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_ATTACHMENTS = 100_000


class BackupError(RuntimeError):
    """Backup or restore validation failure."""


@dataclass
class BackupManifest:
    database: str
    sha256: str
    schema_version: int
    app_version: str
    created_at: str
    workspace_kind: str
    workspace_id: str
    attachments: dict[str, str] = field(default_factory=dict)
    legacy_unpinned_attachments: list[str] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _hash(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise BackupError("invalid SHA-256 digest in manifest or database")
    return value


def _safe_relpath(name: str) -> str:
    if not name or name != Path(name).name or name in {".", ".."} or "\\" in name:
        raise BackupError(f"unsafe database path in manifest: {name!r}")
    if name != "workspace.sqlite":
        raise BackupError("unsafe database filename; expected workspace.sqlite")
    return name


def _safe_attachment_relpath(rel: str) -> Path:
    parts = rel.split("/")
    if (
        len(parts) < 2
        or parts[0] not in {"documents", "reports"}
        or any(p in {"", ".", ".."} or "\\" in p or "\x00" in p for p in parts)
    ):
        raise BackupError(f"unsafe attachment path in manifest: {rel!r}")
    return Path(*parts)


def _reject_symlinks(path: Path) -> None:
    """Reject symlinks in path components, not just the leaf."""
    for part in (path, *path.parents):
        if part.is_symlink():
            raise BackupError("symlink rejected in backup or restore path")


def _regular_file(path: Path, label: str) -> None:
    _reject_symlinks(path)
    if not path.is_file():
        raise BackupError(f"{label} missing or not a regular file")


def _managed_report_rel(raw: str) -> str:
    """Map old absolute report references to the local reports subtree only.

    Never open the original absolute path; it may belong to a prior restored
    workspace. A legacy path outside reports is unsupported.
    """
    if raw.startswith("/"):
        parts = raw.split("/")
        if parts.count("reports") != 1:
            raise BackupError("legacy report path cannot be safely mapped to the workspace")
        raw = "/".join(parts[parts.index("reports") :])
    rel = _safe_attachment_relpath(raw)
    if rel.parts[0] != "reports":
        raise BackupError("snapshot artifact must belong to reports/")
    return rel.as_posix()


def _db_refs(conn: sqlite3.Connection) -> dict[str, str | None]:
    refs: dict[str, str | None] = {}
    cols = {r[1] for r in conn.execute("PRAGMA table_info(source_document)")}
    queries = []
    if "managed_path" in cols:
        queries.append("SELECT managed_path, sha256 FROM source_document WHERE managed_path <> ''")
    if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dossier_version'"
    ).fetchone():
        queries.append("SELECT pdf_path, pdf_sha256 FROM dossier_version WHERE pdf_path <> ''")

    def record(rel: str, digest: str | None) -> None:
        _safe_attachment_relpath(rel)
        previous = refs.get(rel)
        if previous is not None and digest is not None and previous != digest:
            raise BackupError(
                "conflicting snapshot attachment hashes; an old report may have been overwritten"
            )
        refs[rel] = digest if digest is not None else previous
        if len(refs) > MAX_ATTACHMENTS:
            raise BackupError("attachment count exceeds backup limit")

    for query in queries:
        for row in conn.execute(query):
            record(str(row[0]), _hash(row[1]))
    # Level 03 stores exact hashes of companion CSV/XLSX in its immutable database
    # manifest. Preserve them as well as the PDF, not a PDF-only backup.
    if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dossier_version'"
    ).fetchone():
        for pdf, raw in conn.execute(
            "SELECT pdf_path, manifest_json FROM dossier_version WHERE pdf_path <> ''"
        ):
            try:
                meta = json.loads(raw)
                files = meta.get("files", {})
                if not isinstance(files, dict):
                    raise BackupError("invalid dossier attachment manifest")
                for artifact in files.values():
                    record(str(artifact["path"]), _hash(artifact["sha256"]))
                if files:
                    record(
                        str(Path(pdf).parent / "manifest.json"),
                        hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    )
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise BackupError("invalid dossier attachment manifest") from exc
    # Other model snapshot tables historically stored absolute paths; use only
    # their managed reports suffix. Older companion hashes were not recorded:
    # these bytes can be backed up but the original snapshot is not attested.
    for table, hash_column, metadata_column in (
        ("model_snapshot", "pdf_sha256", "manifest_json"),
        ("bank_snapshot", "sha256", "assumptions_json"),
        ("credit_snapshot", "sha256", "assumptions_json"),
    ):
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone():
            continue
        for pdf, csv, xlsx, digest, raw in conn.execute(
            f"SELECT pdf_path,csv_path,xlsx_path,{hash_column},{metadata_column} FROM {table}"
        ):
            try:
                meta = json.loads(raw)
                hashes = meta.get("artifact_hashes", {})
                if not isinstance(hashes, dict):
                    raise BackupError("invalid snapshot artifact hash mapping")
                for name, artifact, expected in (
                    ("pdf", pdf, digest),
                    ("csv", csv, hashes.get("csv")),
                    ("xlsx", xlsx, hashes.get("xlsx")),
                ):
                    if artifact:
                        rel = _managed_report_rel(str(artifact))
                        record(rel, _hash(expected) if expected else None)
                    elif name == "pdf" and expected:
                        raise BackupError("snapshot PDF digest has no managed path")
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise BackupError("invalid model snapshot attachment metadata") from exc
    return refs


def _inspect_snapshot(
    path: Path, *, schema: int | None, kind: str, workspace_id: str
) -> tuple[int, dict[str, str | None]]:
    """Read the actual completed snapshot, so its attachments and identity agree."""
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        conn.execute("PRAGMA trusted_schema = OFF")
        conn.execute("PRAGMA query_only = ON")
        if not integrity_ok(conn) or foreign_key_violations(conn):
            raise BackupError("snapshot failed integrity or foreign key check")
        actual_schema = current_user_version(conn)
        if not 1 <= actual_schema <= SCHEMA_VERSION or (
            schema is not None and actual_schema != schema
        ):
            raise BackupError("snapshot schema version mismatch")
        meta = dict(conn.execute("SELECT key,value FROM workspace_meta"))
        if meta.get("kind") != kind or meta.get("workspace_id") != workspace_id:
            raise BackupError("snapshot workspace identity does not match manifest")
        return actual_schema, _db_refs(conn)
    except sqlite3.Error as exc:
        raise BackupError("invalid snapshot database") from exc
    finally:
        conn.close()


def _copy_verified(src: Path, dst: Path, expected: str, *, read_only: bool = False) -> None:
    _regular_file(src, "referenced attachment")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if sha256_file(dst) != expected:
        raise BackupError("attachment hash mismatch (corrupt or changed during copy)")
    dst.chmod(0o400 if read_only else 0o600)


def _read_manifest(backup_dir: Path) -> BackupManifest:
    _reject_symlinks(backup_dir)
    path = backup_dir / "manifest.json"
    _regular_file(path, "manifest")
    if path.stat().st_size > MAX_MANIFEST_BYTES:
        raise BackupError("backup manifest exceeds size limit")
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise BackupError("manifest must be a JSON object")
        name = _safe_relpath(
            data.get("database", "") if isinstance(data.get("database"), str) else ""
        )
        expected = _hash(data.get("sha256"))
        schema = data.get("schema_version")
        if type(schema) is not int or not 1 <= schema <= SCHEMA_VERSION:
            raise BackupError("unsupported backup schema version")
        kind, identity = data.get("workspace_kind"), data.get("workspace_id")
        if kind not in {"demo", "real"} or not isinstance(identity, str) or not identity:
            raise BackupError("invalid backup workspace identity")
        attachments = data.get("attachments", {})
        if not isinstance(attachments, dict) or len(attachments) > MAX_ATTACHMENTS:
            raise BackupError("invalid or oversized manifest attachments")
        validated = {}
        for rel, digest in attachments.items():
            _safe_attachment_relpath(rel)
            validated[rel] = _hash(digest)
        created, version = data.get("created_at"), data.get("app_version")
        if not isinstance(created, str) or not isinstance(version, str):
            raise BackupError("invalid backup metadata")
        datetime.fromisoformat(created)
        legacy = data.get("legacy_unpinned_attachments", [])
        if (
            not isinstance(legacy, list)
            or not all(isinstance(item, str) for item in legacy)
            or len(set(legacy)) != len(legacy)
            or not set(legacy).issubset(validated)
        ):
            raise BackupError("invalid legacy attachment disclosure")
        return BackupManifest(
            name, expected, schema, version, created, kind, identity, validated, legacy
        )
    except (ValueError, TypeError, UnicodeError) as exc:
        raise BackupError("manifest is not valid JSON or metadata") from exc


def create_backup(
    db_path: Path,
    backups_dir: Path,
    *,
    workspace_kind: str,
    workspace_id: str,
    documents_dir: Path | None = None,
) -> Path:
    """Publish only a fully verified snapshot and its exact referenced attachments."""
    if workspace_kind not in {"demo", "real"} or not workspace_id:
        raise BackupError("invalid workspace identity")
    _regular_file(db_path, "workspace database")
    _reject_symlinks(backups_dir)
    backups_dir.mkdir(parents=True, exist_ok=True)
    ws_root = db_path.parent if documents_dir is None else documents_dir.parent
    _reject_symlinks(ws_root)
    stage = Path(tempfile.mkdtemp(prefix=".backup-incomplete-", dir=backups_dir))
    try:
        final = stage / "workspace.sqlite"
        src = connect(db_path, create=False)
        try:
            dst = sqlite3.connect(final)
            try:
                src.backup(dst)
                dst.commit()
            finally:
                dst.close()
        finally:
            src.close()

        schema, refs = _inspect_snapshot(
            final, schema=None, kind=workspace_kind, workspace_id=workspace_id
        )
        digest = sha256_file(final)
        attachments: dict[str, str] = {}
        legacy: list[str] = []
        for rel, expected in refs.items():
            rel_path = _safe_attachment_relpath(rel)
            source = ws_root / rel_path
            if expected is None:
                _regular_file(source, "legacy report attachment")
                expected = sha256_file(source)
                legacy.append(rel)
            _copy_verified(source, stage / rel_path, expected)
            attachments[rel] = expected
        manifest = BackupManifest(
            "workspace.sqlite",
            digest,
            schema,
            __version__,
            datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            workspace_kind,
            workspace_id,
            attachments,
            sorted(legacy),
        )
        manifest_path = stage / "manifest.json"
        manifest_path.write_text(
            json.dumps(asdict(manifest), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        _read_manifest(stage)
        # Flush files before publishing; the backup is visible only after a same-filesystem rename.
        for file in stage.rglob("*"):
            if file.is_file():
                with file.open("rb") as handle:
                    os.fsync(handle.fileno())
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        dest = backups_dir / f"{workspace_kind}-{stamp}"
        if dest.exists():
            raise BackupError("backup name collision")
        stage.rename(dest)
        return dest
    except (OSError, sqlite3.Error) as exc:
        raise BackupError("backup could not be completed; prior backups preserved") from exc
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)


def restore_backup(
    backup_dir: Path,
    staging_dir: Path,
    *,
    target_db: Path | None = None,
    switch: bool = False,
) -> Path:
    """Validate into a new staging directory; never replace an existing workspace.

    The legacy switch option is retained only for creation of a fresh workspace
    directory. Existing data remains untouched until an independently verified
    restored copy is explicitly opened.
    """
    man = _read_manifest(backup_dir)
    src = backup_dir / man.database
    _regular_file(src, "backup database")
    if sha256_file(src) != man.sha256:
        raise BackupError("snapshot hash mismatch (corrupt or modified backup)")
    _reject_symlinks(staging_dir)
    if staging_dir.exists():
        raise BackupError("restore requires a new staging directory")
    if switch:
        if target_db is None or target_db.name != "workspace.sqlite":
            raise BackupError("fresh target workspace.sqlite required when switch=True")
        _reject_symlinks(target_db.parent)
        if target_db.parent.exists():
            raise BackupError(
                "refusing to replace existing workspace; restore to a fresh directory"
            )
        if target_db.parent == staging_dir or staging_dir in target_db.parent.parents:
            raise BackupError("staging and fresh workspace must be separate")
    staging_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(mode=0o700, exist_ok=False)
    restored = staging_dir / "restored.sqlite"
    complete = False
    target_stage: Path | None = None
    try:
        shutil.copyfile(src, restored)
        if sha256_file(restored) != man.sha256:
            raise BackupError("staged database hash mismatch")
        _, refs = _inspect_snapshot(
            restored,
            schema=man.schema_version,
            kind=man.workspace_kind,
            workspace_id=man.workspace_id,
        )
        if set(refs) != set(man.attachments) or any(
            digest is not None and man.attachments[rel] != digest for rel, digest in refs.items()
        ):
            raise BackupError(
                "database references missing/unverified attachment or extra manifest entry"
            )
        if set(man.legacy_unpinned_attachments) != {
            rel for rel, digest in refs.items() if digest is None
        }:
            raise BackupError("backup legacy attachment disclosure does not match snapshot")
        for rel, expected in man.attachments.items():
            rel_path = _safe_attachment_relpath(rel)
            _copy_verified(backup_dir / rel_path, staging_dir / rel_path, expected)

        if switch and target_db is not None:
            target_db.parent.parent.mkdir(parents=True, exist_ok=True)
            target_stage = Path(
                tempfile.mkdtemp(prefix=".restore-incomplete-", dir=target_db.parent.parent)
            )
            shutil.copyfile(restored, target_stage / target_db.name)
            if sha256_file(target_stage / target_db.name) != man.sha256:
                raise BackupError("fresh database copy hash mismatch")
            for rel, expected in man.attachments.items():
                rel_path = _safe_attachment_relpath(rel)
                _copy_verified(
                    staging_dir / rel_path, target_stage / rel_path, expected, read_only=True
                )
            write_manifest(
                target_stage / "manifest.json",
                WorkspaceManifest(
                    man.workspace_id,
                    man.workspace_kind,
                    man.schema_version,
                    man.app_version,
                    man.created_at,
                ),
            )
            if target_db.parent.exists():
                raise BackupError("fresh target now exists; refusing to overwrite")
            target_stage.rename(target_db.parent)
        complete = True
        return restored
    except (OSError, sqlite3.Error) as exc:
        raise BackupError("restore could not be completed; existing workspace preserved") from exc
    finally:
        if not complete:
            shutil.rmtree(staging_dir, ignore_errors=True)
        if target_stage is not None and target_stage.exists():
            shutil.rmtree(target_stage, ignore_errors=True)


def latest_backup_time(
    backups_dir: Path, workspace_kind: str, workspace_id: str | None = None
) -> str | None:
    if not backups_dir.exists():
        return None
    candidates = []
    for path in backups_dir.iterdir():
        if not path.is_dir() or not path.name.startswith(workspace_kind + "-"):
            continue
        try:
            man = _read_manifest(path)
            if man.workspace_kind == workspace_kind and (
                workspace_id is None or man.workspace_id == workspace_id
            ):
                candidates.append(man.created_at)
        except (BackupError, OSError):
            continue
    return max(candidates, default=None)
