"""Workspace create/open, demo/real separation, and Level 02 synthetic demo seeding."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from vanguard.application import companies as companies_svc
from vanguard.application import data_desk as data_desk_svc
from vanguard.application import evidence as evidence_svc
from vanguard.application.demo_bank import seed_demo_bank_facts
from vanguard.application.demo_market import seed_demo_market
from vanguard.application.demo_portfolio import seed_demo_portfolio
from vanguard.infrastructure.audit import record_event
from vanguard.infrastructure.db import connect, integrity_ok, transaction
from vanguard.infrastructure.manifest import (
    WorkspaceManifest,
    new_manifest,
    read_manifest,
    write_manifest,
)
from vanguard.infrastructure.migrations import SCHEMA_VERSION, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import companies_repo, data_desk_repo


@dataclass
class Workspace:
    kind: str
    path: Path
    db_path: Path
    manifest: WorkspaceManifest

    @property
    def sample_mode(self) -> bool:
        return self.kind == "demo"


def _repo_fixtures_dir() -> Path | None:
    """Locate bundled synthetic fixtures when running from the repository tree."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "fixtures"
        if (cand / "synthetic_corporate_facts.csv").is_file():
            return cand
    return None


def _seed_demo(conn: sqlite3.Connection, paths: AppPaths) -> None:
    """Seed demo workspace with synthetic issuers, vault document, and synthetic facts."""
    if companies_repo.get_issuer_by_code(conn, "DEMO-CORP") is not None:
        return

    corp = companies_svc.create_company(
        conn,
        code="DEMO-CORP",
        name_en="Cedar Sample Manufacturing",
        name_ar="شركة الأرز النموذجية للصناعة",
        sector="Manufacturing",
        model_type="corporate",
        fiscal_year_end="12-31",
        default_currency="USD",
        default_basis="as-reported",
        notes="Synthetic demo corporate issuer (not a real listing).",
        initial_exchange="DEMO",
        initial_ticker="CMFG",
        effective_from="2020-01-01",
    )
    companies_repo.add_alias(conn, corp.id, "الأرز للصناعة", language="ar")
    companies_repo.add_alias(conn, corp.id, "Cedar Mfg", language="en")
    secs = companies_repo.list_securities(conn, corp.id)
    if secs:
        companies_svc.record_ticker_rename(
            conn,
            security_id=secs[0].id,
            exchange="DEMO",
            new_ticker="CEDR",
            effective_from="2024-01-01",
        )
    companies_repo.set_watchlist(conn, corp.id, watched=True)

    bank = companies_svc.create_company(
        conn,
        code="DEMO-BANK",
        name_en="Levant Sample Commercial Bank",
        name_ar="بنك الشام النموذجي التجاري",
        sector="Banking",
        model_type="bank",
        fiscal_year_end="12-31",
        default_currency="USD",
        default_basis="as-reported",
        notes="Synthetic demo bank issuer (not a real listing).",
        initial_exchange="DEMO",
        initial_ticker="LSCB",
        effective_from="2021-01-01",
    )
    companies_repo.add_alias(conn, bank.id, "بنك الشام التجاري", language="ar")
    companies_repo.set_watchlist(conn, bank.id, watched=True)

    fixtures = _repo_fixtures_dir()
    if fixtures is not None:
        src_md = fixtures / "synthetic_corporate_source.md"
        if src_md.is_file():
            evidence_svc.attach_document(
                conn,
                paths.workspace_documents("demo"),
                src_md,
                issuer_id=corp.id,
                publication_date="2025-03-15",
                period_label="FY2023-FY2024",
                language="en",
                source_note="Synthetic corporate annual statements fixture",
            )
        csv_path = fixtures / "synthetic_corporate_facts.csv"
        if csv_path.is_file():
            staged = data_desk_svc.stage_import_file(conn, csv_path)
            if not staged.file_errors:
                data_desk_svc.commit_staged_import(
                    conn,
                    staged,
                    tolerance=Decimal(0),
                    reason="Demo workspace synthetic seed",
                )

        # Level 05: labelled demo bank loader (fixture format differs from importer)
        bank_csv = fixtures / "synthetic_bank_facts.csv"
        if bank_csv.is_file():
            seed_demo_bank_facts(conn, issuer_id=bank.id, fixtures_dir=fixtures)


def open_or_create_workspace(paths: AppPaths, kind: str) -> Workspace:
    if kind not in {"demo", "real"}:
        raise ValueError(f"unknown workspace kind: {kind}")
    paths.ensure()
    ws_dir = paths.workspace_dir(kind)
    managed = (
        ws_dir,
        paths.workspace_documents(kind),
        paths.workspace_reports(kind),
        paths.workspace_db(kind),
        paths.workspace_manifest(kind),
    )
    if any(part.is_symlink() for path in managed for part in (path, *path.parents)):
        raise ValueError("Symlinked workspace path rejected")
    ws_dir.mkdir(parents=True, exist_ok=True)
    paths.workspace_documents(kind).mkdir(parents=True, exist_ok=True)
    paths.workspace_reports(kind).mkdir(parents=True, exist_ok=True)
    db_path = paths.workspace_db(kind)
    man_path = paths.workspace_manifest(kind)

    if not man_path.exists():
        if db_path.exists():
            raise ValueError(
                "Existing workspace database has no manifest; verify a backup before opening"
            )
        man = new_manifest(kind)
        write_manifest(man_path, man)
    else:
        man = read_manifest(man_path)
        if man.kind != kind:
            raise ValueError(f"manifest kind {man.kind} does not match requested {kind}")

    if db_path.exists():
        existing = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            if existing.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='workspace_meta'"
            ).fetchone():
                metadata = dict(existing.execute("SELECT key,value FROM workspace_meta"))
                if metadata.get("workspace_id") != man.workspace_id or metadata.get("kind") != kind:
                    raise ValueError("Workspace database identity does not match manifest")
            else:
                raise ValueError("Existing database is not a recognized workspace")
        finally:
            existing.close()
    migrate(db_path)

    conn = connect(db_path)
    try:
        with transaction(conn):
            conn.execute(
                "INSERT INTO workspace_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("workspace_id", man.workspace_id),
            )
            conn.execute(
                "INSERT INTO workspace_meta (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("kind", kind),
            )
            record_event(
                conn,
                action="workspace.open",
                entity_type="workspace",
                entity_id=man.workspace_id,
                summary=f"Opened {kind} workspace",
            )
        data_desk_repo.seed_default_taxonomy(conn)
        if kind == "demo":
            _seed_demo(conn, paths)
            seed_demo_market(conn)
            seed_demo_portfolio(conn)
        if not integrity_ok(conn):
            raise RuntimeError("workspace failed integrity_check after open")
    finally:
        conn.close()

    if man.schema_version != SCHEMA_VERSION:
        man.schema_version = SCHEMA_VERSION
        write_manifest(man_path, man)

    return Workspace(kind=kind, path=ws_dir, db_path=db_path, manifest=man)


def workspace_counts(db_path: Path) -> dict[str, int]:
    conn = connect(db_path, create=False)
    try:
        tables = {
            str(r[0])
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

        def count(table: str, where: str = "") -> int:
            if table not in tables:
                return 0
            q = f"SELECT COUNT(*) FROM {table}" + (f" WHERE {where}" if where else "")
            row = conn.execute(q).fetchone()
            return int(row[0]) if row else 0

        return {
            "issuers": count("issuer", "archived_at IS NULL"),
            "source_documents": count("source_document"),
            "revisions": count("statement_revision"),
            "facts": count("fact"),
            "stale_markers": count("stale_marker", "resolved_at IS NULL"),
            "audit_events": count("audit_event"),
            "settings": count("setting"),
        }
    finally:
        conn.close()
