"""Evidence vault: immutable content-addressed document storage."""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from vanguard.infrastructure.xlsx_safety import UnsafeWorkbook, validate_xlsx_archive

MAX_DOCUMENT_BYTES = 50 * 1024 * 1024  # 50 MB approved default

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


class VaultError(ValueError):
    """Rejected evidence file or vault integrity failure."""


@dataclass(frozen=True)
class StoredDocument:
    sha256: str
    size_bytes: int
    media_type: str
    managed_relpath: str
    managed_abspath: Path
    original_name: str
    deduplicated: bool


def sanitize_display_name(raw_name: str) -> str:
    """Keep only the base filename as metadata; never use for filesystem paths."""
    name = raw_name.replace("\\", "/").split("/")[-1].strip()
    if not name or name in {".", ".."}:
        return "unnamed_document"
    return name[:200]


def _check_signature(path: Path, ext: str) -> None:
    with path.open("rb") as f:
        head = f.read(4096)
    if ext == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise VaultError("file has .pdf extension but does not start with %PDF- signature")
    elif ext == ".png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            raise VaultError("file has .png extension but invalid PNG signature")
    elif ext in {".jpg", ".jpeg"}:
        if not head.startswith(b"\xff\xd8\xff"):
            raise VaultError("file has JPEG extension but invalid JPEG signature")
    elif ext == ".xlsx":
        if not zipfile.is_zipfile(path):
            raise VaultError("file has .xlsx extension but is not a valid ZIP archive")
        try:
            with zipfile.ZipFile(path, "r") as zf:
                validate_xlsx_archive(zf, max_expanded_bytes=MAX_DOCUMENT_BYTES * 4)
        except (UnsafeWorkbook, zipfile.BadZipFile) as exc:
            raise VaultError(str(exc)) from exc
    elif ext in {".csv", ".md", ".txt"}:
        if b"\x00" in head:
            raise VaultError("binary NUL byte found in text/CSV document")
        try:
            head.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise VaultError("text/CSV document is not valid UTF-8") from exc


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def store_document(
    source_path: Path,
    documents_dir: Path,
    *,
    max_bytes: int = MAX_DOCUMENT_BYTES,
) -> StoredDocument:
    """Validate and store an immutable copy of source_path in documents_dir."""
    p = Path(source_path)
    if p.is_symlink():
        raise VaultError("symlinks are rejected as evidence sources")
    if not p.is_file():
        raise VaultError(f"source file not found: {p}")

    ext = p.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise VaultError(f"disallowed file type {ext!r}; allowed: {sorted(ALLOWED_EXTENSIONS)}")

    size = p.stat().st_size
    if size <= 0:
        raise VaultError("empty file rejected")
    if size > max_bytes:
        raise VaultError(f"file size {size} bytes exceeds limit {max_bytes} bytes")

    # Stage bytes once with a hard read limit; hash and validate those exact bytes.
    if any(part.is_symlink() for part in (documents_dir, *documents_dir.parents)):
        raise VaultError("symlinked vault directory rejected")
    documents_dir.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".evidence-", dir=documents_dir)
    tmp = Path(name)
    count = 0
    digest_builder = hashlib.sha256()
    dedup = False
    try:
        # Refuse a leaf symlink even if the source changed after the initial check.
        with os.fdopen(fd, "wb") as target:
            source_fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | os.O_NONBLOCK)
            with os.fdopen(source_fd, "rb") as source:
                before = os.fstat(source.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise VaultError("source is not a regular file")
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    count += len(chunk)
                    if count > max_bytes:
                        raise VaultError("file exceeds size limit during copy")
                    digest_builder.update(chunk)
                    target.write(chunk)
                after = os.fstat(source.fileno())
                if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                    after.st_size,
                    after.st_mtime_ns,
                    after.st_ctime_ns,
                ):
                    raise VaultError("source changed during copy; retry from a stable file")
            target.flush()
            os.fsync(target.fileno())
        if count == 0:
            raise VaultError("empty file rejected")
        _check_signature(tmp, ext)
        digest = digest_builder.hexdigest()
        if sha256_path(tmp) != digest:
            raise VaultError("source changed during copy; retry from a stable file")
        rel = f"documents/{digest[:2]}/{digest}"
        dest = documents_dir / digest[:2] / digest
        if dest.parent.is_symlink() or dest.is_symlink():
            raise VaultError("symlinked managed document rejected")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp.chmod(0o400)
        try:
            # Atomically publish without replacing an existing object.
            os.link(tmp, dest)
        except FileExistsError:
            if dest.is_symlink() or not dest.is_file() or sha256_path(dest) != digest:
                raise VaultError(
                    "existing vault object hash mismatch (vault corruption detected)"
                ) from None
            dedup = True
    except OSError as exc:
        raise VaultError("unable to copy evidence safely") from exc
    finally:
        tmp.unlink(missing_ok=True)

    return StoredDocument(
        sha256=digest,
        size_bytes=count,
        media_type=ALLOWED_EXTENSIONS[ext],
        managed_relpath=rel,
        managed_abspath=dest,
        original_name=sanitize_display_name(p.name),
        deduplicated=dedup,
    )


def resolve_managed_path(workspace_dir: Path, managed_relpath: str) -> Path:
    """Safely resolve a stored managed_relpath inside workspace_dir (no traversal)."""
    if not managed_relpath or managed_relpath.startswith("/") or ".." in managed_relpath:
        raise VaultError(f"unsafe managed path: {managed_relpath!r}")
    root = workspace_dir.resolve()
    target = (root / managed_relpath).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise VaultError(f"managed path escapes workspace: {managed_relpath!r}") from exc
    return target


def open_in_system_viewer(path: Path) -> bool:
    """Open a managed document with the OS viewer without shell interpolation."""
    if not path.is_file():
        return False
    cmd = ["xdg-open", str(path)] if sys.platform.startswith("linux") else ["open", str(path)]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False
