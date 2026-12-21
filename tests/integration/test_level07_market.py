import csv
from contextlib import closing
from dataclasses import replace
from decimal import Decimal

import pytest

from vanguard.application import market
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.infrastructure.db import DatabaseError, connect, transaction
from vanguard.infrastructure.migrations import current_user_version, load_migrations, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import market_repo

ASOF = "2026-01-15"


@pytest.fixture
def db(tmp_path):
    ws = open_or_create_workspace(
        AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config"), "demo"
    )
    with closing(connect(ws.db_path, create=False)) as conn:
        yield conn


def test_revision_as_of_and_duplicate(db):
    series = next(s for s in market_repo.list_series(db) if s.kind == "fx")
    original = market_repo.observations(db, series.id, as_of=ASOF)[0]
    with pytest.raises(ValueError, match="Duplicate"), transaction(db):
        market_repo.record_observation(db, replace(original, id=""), as_of=ASOF)
    with transaction(db):
        new = market_repo.record_observation(
            db,
            replace(
                original,
                id="",
                value_text="2.1",
                released="2026-01-02",
                reason="Synthetic correction",
            ),
            as_of=ASOF,
            revise=True,
        )
    assert new.supersedes_id == original.id and new.revision == 2
    assert market_repo.observations(db, series.id, as_of="2025-12-31") == [original]
    assert market_repo.observations(db, series.id, as_of=ASOF) == [new]
    assert market_repo.observations(db, series.id, as_of=ASOF, history=True) == [original, new]


def test_atomic_import_csv_and_xlsx(db, tmp_path):
    import openpyxl

    s = next(s for s in market_repo.list_series(db) if s.kind == "fx")
    file = tmp_path / "rows.csv"
    file.write_text(
        "observed,released,value,scale,source,verified\n2026-01-01,2026-01-01,2.50,1,Test,yes\n2025-12-31,2025-12-31,2,1,Test,yes\n"
    )
    stage = market.stage_file(file, s, as_of=ASOF)
    assert not stage.errors and len(stage.items) == 2
    with pytest.raises(ValueError, match="Duplicate"):
        market.commit_stage(db, stage, as_of=ASOF)
    assert len(market_repo.observations(db, s.id, as_of=ASOF)) == 1
    file.write_text(
        "observed,released,value,scale,source,verified\n2026-01-01,2026-01-01,2.50,1,Test,yes\n"
    )
    stage = market.stage_file(file, s, as_of=ASOF)
    assert market.commit_stage(db, stage, as_of=ASOF) == 1
    assert "SHA256=" in market_repo.observations(db, s.id, as_of=ASOF)[-1].source
    book = openpyxl.Workbook()
    book.active.append(list(market.HEADERS[:6]))
    book.active.append(["2026-01-02", "2026-01-02", "=1+2", 1, "Test", "yes"])
    xlsx = tmp_path / "bad.xlsx"
    book.save(xlsx)
    assert market.stage_file(xlsx, s, as_of=ASOF).errors


def test_screen_exclusions_filters_and_csv(db, tmp_path):
    screen = market.build_screen(db, as_of="2025-12-31", period_end="2024-12-31")
    assert {r.model for r in screen.rows} >= {"corporate", "bank"}
    assert not screen.eligible_ids and screen.median is None
    corp = market.build_screen(db, as_of="2025-12-31", period_end="2024-12-31", model="corporate")
    assert len(corp.eligible_ids) == 1
    row = next(r for r in corp.rows if r.security_id in corp.eligible_ids)
    assert row.values["MARKET.PE"].value == Decimal(11)
    assert row.values["MARKET.CAP"].value == Decimal(1320)
    assert corp.percentiles == {} and corp.median is None
    stale = market.build_screen(db, as_of="2026-01-15", period_end="2024-12-31", max_age=7)
    assert not stale.eligible_ids
    assert any("Stale" in reason for reason in stale.excluded.values())
    file = tmp_path / "screen.csv"
    market.export_screen(file, corp)
    with file.open() as stream:
        rows = list(csv.DictReader(stream))
    pe = next(r for r in rows if r["metric"] == "MARKET.PE" and r["security_id"] == row.security_id)
    assert pe["value"] == "11" and pe["sample_n"] == "1" and pe["input_ids"]
    with transaction(db):
        market_repo.save_screen(db, "Test", {"model": "corporate", "max_age": 7})
    assert market_repo.list_screens(db)["Test"]["max_age"] == 7


def test_upgrade_v7_wal_rollback(tmp_path):
    path = tmp_path / "migration.db"
    migrate(path, migrations=[m for m in load_migrations() if m.version <= 7])
    with closing(connect(path, create=False)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        with transaction(conn):
            conn.execute("INSERT INTO setting(key,value) VALUES ('wal-test','retained')")
        with pytest.raises(DatabaseError):
            migrate(path, fail_at_version=8)
        assert current_user_version(conn) == 7
        assert (
            conn.execute("SELECT value FROM setting WHERE key='wal-test'").fetchone()[0]
            == "retained"
        )
    assert migrate(path, migrations=[m for m in load_migrations() if m.version <= 8]) == 8
    with closing(connect(path, create=False)) as conn:
        assert (
            conn.execute("SELECT value FROM setting WHERE key='wal-test'").fetchone()[0]
            == "retained"
        )


def test_real_workspace_starts_empty(tmp_path):
    ws = open_or_create_workspace(
        AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config"), "real"
    )
    with closing(connect(ws.db_path, create=False)) as conn:
        assert market_repo.list_series(conn) == []


def test_explicit_macro_assumption_revision(db):
    from vanguard.application.forecast import ensure_base_scenario
    from vanguard.infrastructure.repositories import companies_repo, forecast_repo

    corp = companies_repo.get_issuer_by_code(db, "DEMO-CORP")
    assert corp is not None
    bundle = ensure_base_scenario(db, corp.id)
    previous = bundle.revision
    series = next(s for s in market_repo.list_series(db) if s.kind == "interest")
    obs = market_repo.observations(db, series.id, as_of=ASOF)[0]
    with pytest.raises(ValueError):
        market.link_scenario_input(
            db,
            issuer_id=corp.id,
            scenario_id=bundle.scenario.id,
            series_id=series.id,
            observation_id=obs.id,
            as_of=ASOF,
            key="interest_rate",
            rationale="",
        )
    revision = market.link_scenario_input(
        db,
        issuer_id=corp.id,
        scenario_id=bundle.scenario.id,
        series_id=series.id,
        observation_id=obs.id,
        as_of=ASOF,
        key="interest_rate",
        rationale="Synthetic illustrative input",
    )
    assert revision != previous.id
    updated = forecast_repo.latest_scenario_revision(db, bundle.scenario.id)
    assert updated.id == revision and updated.revision_no == previous.revision_no + 1
    assumption = next(
        a for a in forecast_repo.load_assumptions(db, revision) if a.key == "interest_rate"
    )
    assert assumption.value == obs.value and obs.id in assumption.source_or_rationale
    assert forecast_repo.load_assumptions(db, previous.id)


def test_two_comparable_peers_and_basis_exclusion(db):
    from vanguard.infrastructure.repositories import companies_repo

    corp = companies_repo.get_issuer_by_code(db, "DEMO-CORP")
    assert corp is not None
    original = companies_repo.list_securities(db, corp.id)[0]
    other = companies_repo.create_issuer(
        db,
        code="TEST-PEER",
        legal_name_en="Synthetic peer",
        sector=corp.sector,
        model_type="corporate",
    )
    sec = companies_repo.create_security(db, issuer_id=other.id, share_class=original.share_class)
    for k, value in [("price", "120"), ("eps", "8")]:
        prior = next(s for s in market_repo.list_series(db, security_id=original.id) if s.kind == k)
        with transaction(db):
            new = market_repo.create_series(
                db, replace(prior, id="", name="peer " + k, security_id=sec.id)
            )
            template = market_repo.observations(db, prior.id, as_of="2025-12-31")[-1]
            market_repo.record_observation(
                db, replace(template, id="", series_id=new.id, value_text=value), as_of="2025-12-31"
            )
    result = market.build_screen(db, as_of="2025-12-31", period_end="2024-12-31", model="corporate")
    assert len(result.eligible_ids) == 2 and result.median == 13
    assert result.percentiles[original.id] == 0 and result.percentiles[sec.id] == 1
    # Another indistinguishable choice of price type makes the price ambiguous.
    p = next(s for s in market_repo.list_series(db, security_id=sec.id) if s.kind == "price")
    with transaction(db):
        alternate = market_repo.create_series(
            db, replace(p, id="", name="Alternate mark", basis="adjusted")
        )
        obs = market_repo.observations(db, p.id, as_of="2025-12-31")[-1]
        market_repo.record_observation(
            db, replace(obs, id="", series_id=alternate.id), as_of="2025-12-31"
        )
    result = market.build_screen(db, as_of="2025-12-31", period_end="2024-12-31", model="corporate")
    assert sec.id not in result.eligible_ids and "unique" in result.excluded[sec.id]
