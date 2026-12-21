"""Application service for the immutable Evidence Vault."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from vanguard.domain.facts import SourceDocumentMeta
from vanguard.infrastructure.repositories import data_desk_repo as repo
from vanguard.infrastructure.vault import (
    MAX_DOCUMENT_BYTES,
    open_in_system_viewer,
    resolve_managed_path,
    sha256_path,
    store_document,
)


def attach_document(
    conn: sqlite3.Connection,
    documents_dir: Path,
    source_path: Path,
    *,
    issuer_id: str | None = None,
    publication_date: str = "",
    period_label: str = "",
    language: str = "en",
    source_note: str = "",
    max_bytes: int = MAX_DOCUMENT_BYTES,
) -> SourceDocumentMeta:
    stored = store_document(source_path, documents_dir, max_bytes=max_bytes)
    return repo.register_source_document(
        conn,
        original_name=stored.original_name,
        sha256=stored.sha256,
        size_bytes=stored.size_bytes,
        media_type=stored.media_type,
        managed_path=stored.managed_relpath,
        issuer_id=issuer_id,
        publication_date=publication_date,
        period_label=period_label,
        language=language,
        source_note=source_note,
    )


def verify_document(conn: sqlite3.Connection, workspace_dir: Path, doc_id: str) -> bool:
    doc = repo.get_source_document(conn, doc_id)
    if not doc.managed_path:
        return False
    target = resolve_managed_path(workspace_dir, doc.managed_path)
    if not target.is_file():
        return False
    return sha256_path(target) == doc.sha256


def open_document(conn: sqlite3.Connection, workspace_dir: Path, doc_id: str) -> bool:
    doc = repo.get_source_document(conn, doc_id)
    if not doc.managed_path:
        return False
    target = resolve_managed_path(workspace_dir, doc.managed_path)
    return open_in_system_viewer(target)
