"""Integration tests for Companies, Securities, Ticker History, Arabic search, and Evidence Vault."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from vanguard.application import companies as companies_svc
from vanguard.application import evidence as evidence_svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.entities import EntityError
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo
from vanguard.infrastructure.vault import VaultError, resolve_managed_path


def _ws(tmp_path: Path):
    paths = AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config")
    ws = open_or_create_workspace(paths, "real")
    return paths, ws


def test_ticker_rename_overlap_archive_and_arabic_search(tmp_path: Path) -> None:
    _paths, ws = _ws(tmp_path)
    conn = connect(ws.db_path)
    try:
        iss = companies_svc.create_company(
            conn,
            code="SYN-01",
            name_en="Palmyra Sample Textiles",
            name_ar="شركة تدمر النموذجية للنسيج",
            sector="Textiles",
            initial_exchange="SYN",
            initial_ticker="PLMT",
            effective_from="2020-01-01",
        )
        companies_repo.add_alias(conn, iss.id, "تدمر للنسيج", language="ar")

        # Arabic search with normalized alef / ta-marbuta
        found = companies_repo.search_issuers(conn, "شركه تدمر")
        assert [i.id for i in found] == [iss.id]
        found_alias = companies_repo.search_issuers(conn, "تدمر للنسيج")
        assert [i.id for i in found_alias] == [iss.id]

        # Rename ticker preserves stable security ID
        secs = companies_repo.list_securities(conn, iss.id)
        assert len(secs) == 1
        sec_id = secs[0].id
        companies_svc.record_ticker_rename(
            conn,
            security_id=sec_id,
            exchange="SYN",
            new_ticker="PALM",
            effective_from="2024-01-01",
        )
        idents = companies_repo.list_identifiers(conn, sec_id)
        assert len(idents) == 2
        assert idents[0].ticker == "PLMT" and idents[0].effective_to == "2023-12-31"
        assert idents[1].ticker == "PALM" and idents[1].effective_to is None
        assert companies_repo.active_ticker_for_issuer(conn, iss.id) == "SYN:PALM"

        # Overlapping duplicate ticker on another security must fail
        iss2 = companies_svc.create_company(
            conn, code="SYN-02", name_en="Other Corp", sector="Textiles"
        )
        sec2 = companies_repo.create_security(conn, issuer_id=iss2.id)
        with pytest.raises(EntityError, match="overlapping"):
            companies_repo.add_identifier(
                conn,
                security_id=sec2.id,
                exchange="SYN",
                ticker="PALM",
                effective_from="2024-06-01",
            )

        # Archive hides from default list but preserves record
        companies_repo.archive_issuer(conn, iss.id, archived=True)
        assert iss.id not in [i.id for i in companies_repo.list_issuers(conn)]
        assert iss.id in [i.id for i in companies_repo.list_issuers(conn, include_archived=True)]
        assert companies_repo.get_security(conn, sec_id).issuer_id == iss.id
    finally:
        conn.close()


def test_evidence_vault_allowlist_dedup_limits_and_safety(tmp_path: Path) -> None:
    paths, ws = _ws(tmp_path)
    docs_dir = paths.workspace_documents("real")
    conn = connect(ws.db_path)
    try:
        # Valid PDF
        pdf = tmp_path / "annual_report.pdf"
        pdf.write_bytes(b"%PDF-1.7\n%synthetic pdf body\n")
        d1 = evidence_svc.attach_document(conn, docs_dir, pdf)
        assert d1.managed_path.startswith("documents/")
        assert "annual_report" not in d1.managed_path
        assert evidence_svc.verify_document(conn, ws.path, d1.id)

        # Dedup identical bytes
        pdf2 = tmp_path / "copy_name.pdf"
        pdf2.write_bytes(b"%PDF-1.7\n%synthetic pdf body\n")
        d2 = evidence_svc.attach_document(conn, docs_dir, pdf2)
        assert d2.id == d1.id and d2.sha256 == d1.sha256

        # Invalid PDF signature rejected
        bad_pdf = tmp_path / "fake.pdf"
        bad_pdf.write_bytes(b"NOT A PDF")
        with pytest.raises(VaultError, match="%PDF-"):
            evidence_svc.attach_document(conn, docs_dir, bad_pdf)

        # Disallowed extension (.xlsm / .sh) rejected
        xlsm = tmp_path / "macro.xlsm"
        xlsm.write_bytes(b"PK\x03\x04dummy")
        with pytest.raises(VaultError, match="disallowed"):
            evidence_svc.attach_document(conn, docs_dir, xlsm)

        # XLSX containing VBA macro part rejected
        bad_xlsx = tmp_path / "sneaky.xlsx"
        with zipfile.ZipFile(bad_xlsx, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("xl/vbaProject.bin", b"macro bytes")
        with pytest.raises(VaultError, match="macro"):
            evidence_svc.attach_document(conn, docs_dir, bad_xlsx)

        # Size limit enforced
        big = tmp_path / "big.txt"
        big.write_bytes(b"A" * 200)
        with pytest.raises(VaultError, match="exceeds limit"):
            evidence_svc.attach_document(conn, docs_dir, big, max_bytes=100)

        # Symlink rejected
        link = tmp_path / "link.pdf"
        link.symlink_to(pdf)
        with pytest.raises(VaultError, match="symlink"):
            evidence_svc.attach_document(conn, docs_dir, link)

        # Path traversal resolution rejected
        with pytest.raises(VaultError):
            resolve_managed_path(ws.path, "../outside.txt")
    finally:
        conn.close()
