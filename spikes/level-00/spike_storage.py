"""VANGUARD OS Level 00 spike: SQLite storage, Decimal TEXT policy, snapshot/restore.

DISPOSABLE SPIKE CODE. Lives in spikes/level-00/ and is never imported by src/.
Synthetic data only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCHEMA_VERSION = 1
_DECIMAL_RE = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")

SCHEMA = """
CREATE TABLE source_document (
    id INTEGER PRIMARY KEY,
    file_name TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE
);
CREATE TABLE fact (
    id INTEGER PRIMARY KEY,
    issuer_id TEXT NOT NULL,
    account_alias TEXT NOT NULL,
    period_end TEXT NOT NULL,
    value_text TEXT,                 -- canonical decimal TEXT, NULL when missing
    value_state TEXT NOT NULL CHECK (value_state IN
        ('Missing','NotApplicable','Entered','Review','Verified','Invalid','Superseded')),
    scale INTEGER NOT NULL,
    currency TEXT NOT NULL,
    unit TEXT NOT NULL,
    source_id INTEGER NOT NULL REFERENCES source_document(id),
    source_locator TEXT NOT NULL,
    UNIQUE (issuer_id, account_alias, period_end),
    -- Missing must have no value; a present value must not be stored as missing.
    CHECK ((value_state = 'Missing' AND value_text IS NULL)
        OR (value_state <> 'Missing' AND value_text IS NOT NULL))
);
"""


class StorageError(Exception):
    """Structured storage error."""


def canonical_decimal_text(raw: str) -> str:
    """Validate a decimal string and return its canonical text. Floats are refused."""
    if not isinstance(raw, str):
        raise StorageError(f"decimal values must be strings, got {type(raw).__name__}")
    text = raw.strip()
    if not _DECIMAL_RE.match(text):
        raise StorageError(f"invalid decimal text: {raw!r}")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:  # pragma: no cover - regex already guards
        raise StorageError(f"invalid decimal text: {raw!r}") from exc
    if not value.is_finite():
        raise StorageError(f"non-finite decimal: {raw!r}")
    return text


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), isolation_level=None)  # explicit transactions
    conn.execute("PRAGMA foreign_keys = ON")
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        conn.close()
        raise StorageError("foreign_keys could not be enabled")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    try:
        conn.executescript(
            "BEGIN;\n" + SCHEMA + f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
        )
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def insert_fact(conn: sqlite3.Connection, **f: object) -> None:
    value = f.get("value_text")
    if value is not None:
        value = canonical_decimal_text(value)  # type: ignore[arg-type]
    conn.execute(
        "INSERT INTO fact (issuer_id, account_alias, period_end, value_text, value_state,"
        " scale, currency, unit, source_id, source_locator)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            f["issuer_id"],
            f["account_alias"],
            f["period_end"],
            value,
            f["value_state"],
            f["scale"],
            f["currency"],
            f["unit"],
            f["source_id"],
            f["source_locator"],
        ),
    )


def read_decimal(conn: sqlite3.Connection, fact_id: int) -> Decimal | None:
    row = conn.execute(
        "SELECT value_text, typeof(value_text) FROM fact WHERE id=?", (fact_id,)
    ).fetchone()
    if row is None:
        raise StorageError(f"fact {fact_id} not found")
    text, typ = row
    if text is None:
        return None
    if typ != "text":
        raise StorageError(f"value stored as {typ}, expected text")
    return Decimal(canonical_decimal_text(text))


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(conn: sqlite3.Connection, dest_dir: str | Path) -> Path:
    """Consistent snapshot via the SQLite backup API, written to temp then renamed."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    final = dest_dir / "snapshot.sqlite"
    tmp = dest_dir / "snapshot.sqlite.tmp"
    target = sqlite3.connect(str(tmp))
    try:
        conn.backup(target)
    finally:
        target.close()
    os.replace(tmp, final)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "database": final.name,
        "sha256": sha256_file(final),
        "attachments": [],  # spike has no attachments; Level 01+ adds manifest entries
    }
    (dest_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return final


def restore(snapshot_dir: str | Path, staging_dir: str | Path) -> Path:
    """Restore into an isolated staging folder after verifying manifest, hash and integrity."""
    snapshot_dir = Path(snapshot_dir)
    staging_dir = Path(staging_dir)
    manifest_path = snapshot_dir / "manifest.json"
    if not manifest_path.exists():
        raise StorageError("manifest missing")
    manifest = json.loads(manifest_path.read_text())
    name = manifest.get("database", "")
    if not name or os.path.basename(name) != name:
        raise StorageError("unsafe database name in manifest")
    src = snapshot_dir / name
    if not src.exists():
        raise StorageError("snapshot database missing")
    if sha256_file(src) != manifest.get("sha256"):
        raise StorageError("snapshot hash mismatch (corrupt or modified backup)")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise StorageError("unsupported schema version")
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged = staging_dir / "restored.sqlite"
    shutil.copy2(src, staged)
    try:
        check = sqlite3.connect(str(staged))
        try:
            ok = check.execute("PRAGMA integrity_check").fetchone()[0]
            fk = check.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            check.close()
    except sqlite3.DatabaseError as exc:
        staged.unlink(missing_ok=True)
        raise StorageError(f"restored database unreadable: {exc}") from exc
    if ok != "ok" or fk:
        staged.unlink(missing_ok=True)
        raise StorageError(f"integrity check failed: {ok}, fk violations: {len(fk)}")
    return staged


def temp_workspace() -> Path:
    return Path(tempfile.mkdtemp(prefix="vanguard-spike-"))
