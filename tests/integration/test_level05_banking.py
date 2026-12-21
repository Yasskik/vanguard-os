"""Level 05 integration: schema v5, demo bank seed, stress/valuation persistence, rollback."""

from __future__ import annotations

import shutil
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from vanguard.application.bank_stress import run_demo_stress_suite
from vanguard.application.bank_valuation import run_demo_bank_valuation
from vanguard.application.banking import build_bank_workspace
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.engine.results import MetricStatus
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
    ws = open_or_create_workspace(paths, "demo")
    return ws


def test_schema_v5(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        assert current_user_version(conn) == SCHEMA_VERSION
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        for t in (
            "bank_profile",
            "bank_mapping_evidence",
            "bank_stress_run",
            "bank_valuation_input",
            "bank_valuation_run",
            "bank_peer_input",
            "bank_snapshot",
        ):
            assert t in tables
    finally:
        conn.close()


def test_schema_v5_snapshot_rollback(tmp_path: Path) -> None:
    db = tmp_path / "v4.sqlite"
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA foreign_keys=ON")
    for m in load_migrations():
        if m.version > 4:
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
    assert int(conn.execute("PRAGMA user_version").fetchone()[0]) == 4
    conn.close()

    migrate(db)
    conn = connect(db, create=False)
    assert current_user_version(conn) == SCHEMA_VERSION
    conn.close()
    pre = db.with_suffix(db.suffix + ".pre-migrate")
    assert pre.exists()
    shutil.copy2(pre, db)
    conn = connect(db, create=False)
    assert current_user_version(conn) == 4
    conn.close()


def test_demo_bank_workspace_kpis(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        bank = companies_repo.get_issuer_by_code(conn, "DEMO-BANK")
        assert bank is not None
        bundle = build_bank_workspace(conn, bank.id, sample_mode=True)
        assert bundle.available
        assert bundle.partial_fixture
        assert len(bundle.facts) >= 8
        npl = bundle.kpis["BANK.NPL"]
        assert npl.status is MetricStatus.READY
        assert npl.value is not None and abs(npl.value - Decimal("0.05")) < TOL
        cov = bundle.kpis["BANK.COVERAGE"]
        assert cov.value is not None and abs(cov.value - Decimal("0.75")) < TOL
        nim = bundle.kpis["BANK.NIM"]
        assert nim.value is not None and abs(nim.value - Decimal("0.05")) < TOL
        car = bundle.kpis["BANK.CAR"]
        assert car.value is not None and abs(car.value - Decimal("0.15")) < TOL
        ld = bundle.kpis["BANK.LOAN_DEPOSIT"]
        assert ld.value is not None and abs(ld.value - Decimal(800) / Decimal(700)) < TOL
        # Fixture gaps
        assert bundle.kpis["BANK.ROA"].status is MetricStatus.NA
        assert bundle.kpis["BANK.ROE"].status is MetricStatus.NA
        assert bundle.kpis["BANK.COST_INCOME"].status is MetricStatus.NA
        # Raw labels preserved
        assert any(f.raw_label == "gross_npl" for f in bundle.facts)
        assert any("Fictional educational" in f.source_note for f in bundle.facts)
    finally:
        conn.close()


def test_missing_rwa_car_na(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        bank = companies_repo.get_issuer_by_code(conn, "DEMO-BANK")
        assert bank is not None
        # Remove RWA fact
        conn.execute(
            "UPDATE fact SET value_text = NULL, value_state = 'Missing' "
            "WHERE account_id = 'risk_weighted_assets'"
        )
        conn.commit()
        bundle = build_bank_workspace(conn, bank.id, sample_mode=True)
        assert bundle.kpis["BANK.CAR"].status is MetricStatus.NA
        assert bundle.kpis["BANK.CAR"].value is None
    finally:
        conn.close()


def test_stress_and_valuation_persist(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        bank = companies_repo.get_issuer_by_code(conn, "DEMO-BANK")
        assert bank is not None
        stress = run_demo_stress_suite(conn, bank.id, persist=True)
        assert stress.cases["Base"].closing_equity == Decimal(162)
        assert stress.cases["Adverse"].closing_equity == Decimal("153.36")
        assert stress.cases["Favorable"].closing_equity == Decimal("163.44")
        n = conn.execute("SELECT COUNT(*) FROM bank_stress_run").fetchone()[0]
        assert int(n) >= 3

        val = run_demo_bank_valuation(conn, bank.id, persist=True)
        assert val.bundle.ddm is not None and val.bundle.ddm.value_per_share is not None
        assert abs(val.bundle.ddm.value_per_share - Decimal("83.333333333333")) < TOL
        assert val.bundle.ri is not None and val.bundle.ri.value is not None
        assert abs(val.bundle.ri.value - Decimal("109.090909090909")) < TOL
        assert not val.bundle.fcff_eligible
        n2 = conn.execute("SELECT COUNT(*) FROM bank_valuation_run").fetchone()[0]
        assert int(n2) >= 1
    finally:
        conn.close()


def test_non_bank_unavailable(demo_ws) -> None:
    conn = connect(demo_ws.db_path, create=False)
    try:
        corp = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
        assert corp is not None
        bundle = build_bank_workspace(conn, corp.id, sample_mode=True)
        assert not bundle.available
        assert "only available for banks" in bundle.unavailable_reason
    finally:
        conn.close()
