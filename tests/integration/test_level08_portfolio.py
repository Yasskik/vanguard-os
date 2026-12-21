import json
from contextlib import closing
from dataclasses import replace
from decimal import Decimal as D

import pytest

from vanguard.application import portfolio as svc
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.engine.market import Observation, Series
from vanguard.domain.engine.portfolio import Event, Portfolio
from vanguard.domain.engine.results import MetricStatus
from vanguard.infrastructure.backup import create_backup, restore_backup
from vanguard.infrastructure.db import DatabaseError, connect, transaction
from vanguard.infrastructure.migrations import current_user_version, load_migrations, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import market_repo, portfolio_repo

TODAY = "2026-12-21"


@pytest.fixture
def ws(tmp_path):
    return open_or_create_workspace(
        AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config"), "demo"
    )


def test_g025_g026_nav_and_reconciliation(ws):
    with closing(connect(ws.db_path, create=False)) as conn:
        p = portfolio_repo.list_portfolios(conn)[0]
        ledger, val = svc.build_valuation(conn, p, "2025-12-30")
        assert ledger.cash[p.base] == 1159
        assert val.nav.value == 2329
        assert val.pnl.value == 329
        assert val.nav.status == MetricStatus.READY
        assert val.holdings[0].mark.observation_id in val.nav.input_ids
        assert svc.performance(conn, p, "2025-12-27", "2025-12-30").value == D(".1645")
        assert all(r.matched for r in svc.reconcile(conn, p))
        assert (
            sum(
                x.value for x in svc.exposures(conn, p, val, ledger) if x.dimension == "Asset class"
            )
            == val.nav.value
        )
        history, dd = svc.nav_history(conn, p, "2025-12-27", "2025-12-30")
        assert history[-1] == ("2025-12-30", D(2329))
        assert dd.value is None  # incomplete intermediate marks
        assert svc.monthly_returns(conn, p, "2025-12-27", "2025-12-30") == []
        # Historical gaps are not forward-filled. Missing, stale, and unverified dates qualify NAV.
        _, missing = svc.build_valuation(conn, p, "2025-12-29")
        assert missing.nav.value is None and missing.nav.status == MetricStatus.QUALIFIED
        _, stale = svc.build_valuation(conn, p, "2026-01-15")
        assert stale.nav.value is None and stale.covered_amount == D(1159)
        assert any("Stale" in x for x in stale.issues)
        _, mismatch = svc.build_valuation(conn, p, "2026-01-01")
        assert mismatch.nav.value is None and "aligned" in " ".join(mismatch.issues)


def test_idempotent_import_and_unsupported_qualifies(ws, tmp_path):
    with closing(connect(ws.db_path, create=False)) as conn:
        p = portfolio_repo.list_portfolios(conn)[0]
        existing = portfolio_repo.events(conn, p.id)
        path = tmp_path / "events.csv"
        svc.export_events(path, existing)
        stage = svc.stage_csv(path, p)
        assert not stage.errors
        svc.commit_batch(conn, stage, today=TODAY)
        assert portfolio_repo.events(conn, p.id) == existing
        conflict = replace(existing[0], amount_text="999")
        with pytest.raises(ValueError, match="Conflicting"):
            svc.commit_batch(conn, svc.StagedEvents((conflict,), ()), today=TODAY)
        review = Event(
            "review", p.id, "2025-12-30", 2, "CFD", source="Synthetic rejected", state="Unsupported"
        )
        with transaction(conn):
            portfolio_repo.post_event(conn, review, today=TODAY)
        _, val = svc.build_valuation(conn, p, "2025-12-30")
        assert val.nav.value is None and val.covered_amount == 2329
        assert svc.performance(conn, p, "2025-12-27", "2025-12-30").value is None
        with transaction(conn):
            portfolio_repo.post_event(
                conn,
                Event(
                    "reverse-review",
                    p.id,
                    "2025-12-30",
                    3,
                    "reverse",
                    source="Synthetic correction",
                    note="remove issue",
                    reversal_of="review",
                ),
                today=TODAY,
            )
        assert svc.build_valuation(conn, p, "2025-12-30")[1].nav.value == 2329


def test_cash_flow_boundary_and_fx_policy(ws):
    with closing(connect(ws.db_path, create=False)) as conn:
        with transaction(conn):
            p = portfolio_repo.create_portfolio(
                conn, Portfolio("p2", "Cash testcase", "demo", "test", "A", "rA")
            )
            portfolio_repo.post_event(
                conn,
                Event(
                    "start",
                    p.id,
                    "2025-12-28",
                    1,
                    "opening_cash",
                    "A",
                    "rA",
                    amount_text="100",
                    source="Synthetic",
                ),
                today=TODAY,
            )
            portfolio_repo.post_event(
                conn,
                Event(
                    "dep",
                    p.id,
                    "2025-12-29",
                    1,
                    "deposit",
                    "A",
                    "rA",
                    amount_text="100",
                    source="Synthetic",
                ),
                today=TODAY,
            )
        assert svc.performance(conn, p, "2025-12-28", "2025-12-30").value is None
        with transaction(conn):
            portfolio_repo.add_boundary(
                conn,
                portfolio_repo.BoundaryRecord(
                    "", p.id, "dep", "100", "200", "Synthetic verified cash statement"
                ),
            )
        assert svc.performance(conn, p, "2025-12-28", "2025-12-30").value == 0
        with transaction(conn):
            portfolio_repo.post_event(
                conn,
                Event(
                    "foreign",
                    p.id,
                    "2025-12-30",
                    1,
                    "deposit",
                    "B",
                    "rB",
                    amount_text="20",
                    source="Synthetic",
                ),
                today=TODAY,
            )
        assert svc.build_valuation(conn, p, "2025-12-30")[1].nav.value is None
        with transaction(conn):
            s = market_repo.create_series(
                conn,
                Series(
                    "fx-pf",
                    "Portfolio test FX",
                    "fx",
                    "Synthetic test",
                    "daily",
                    "Test",
                    "B/A",
                    quote_base="A",
                    quote_counter="B",
                    purpose="portfolio",
                    quote_base_regime="rA",
                    quote_counter_regime="rB",
                ),
            )
            market_repo.record_observation(
                conn,
                Observation("", s.id, "2025-12-30", "2025-12-30", "2", 1, "Synthetic", True),
                as_of=TODAY,
            )
        _, val = svc.build_valuation(conn, p, "2025-12-30")
        assert val.nav.value == 210 and val.external_flows.value == 210
        assert svc.translate(conn, p, D(20), ("B", "other"), "2025-12-30").amount is None
        assert svc.translate(conn, p, D(20), ("B", "rB"), "2025-12-31").amount is None


def test_benchmark_and_snapshot_immutable_restore(ws, tmp_path):
    from PySide6.QtWidgets import QApplication

    from vanguard.infrastructure.portfolio_pdf import write_portfolio_pdf

    app = QApplication.instance() or QApplication([])
    assert app is not None
    with closing(connect(ws.db_path, create=False)) as conn:
        p = portfolio_repo.list_portfolios(conn)[0]
        with transaction(conn):
            s = market_repo.create_series(
                conn,
                Series(
                    "bench",
                    "Synthetic total return benchmark",
                    "benchmark",
                    "Synthetic total-return",
                    "daily",
                    "Test",
                    "index points",
                    currency="XTS",
                    denomination="demo-regime",
                    basis="total-return",
                ),
            )
            for day, value in (("2025-12-27", "100"), ("2025-12-30", "105")):
                market_repo.record_observation(
                    conn,
                    Observation("", s.id, day, day, value, 1, "Synthetic benchmark", True),
                    as_of=TODAY,
                )
            bad = market_repo.create_series(
                conn, replace(s, id="price-only", name="Price only", basis="price-only")
            )
            snap = svc.freeze_report(conn, p, "2025-12-27", "2025-12-30", s.id)
        assert svc.benchmark_return(conn, p, s.id, "2025-12-27", "2025-12-30").value == D(".05")
        assert svc.benchmark_return(conn, p, bad.id, "2025-12-27", "2025-12-30").value is None
        assert svc.benchmark_return(conn, p, s.id, "2025-12-28", "2025-12-30").value is None
        data = json.loads(snap.body_json)
        assert any(t["metric"] == "PF.NAV" and t["value"] == "2329" for t in data["traces"])
        assert data["observation_lineage"] and data["events"]
        svc.write_snapshot_json(tmp_path / "snapshot.json", snap)
        svc.write_snapshot_csv(tmp_path / "snapshot.csv", snap)
        write_portfolio_pdf(tmp_path / "snapshot.pdf", snap)
        assert (tmp_path / "snapshot.pdf").read_bytes().startswith(b"%PDF")
        assert (tmp_path / "snapshot.json").read_text() == snap.body_json
        # Later market revision must not mutate frozen payload.
        mark = svc.build_valuation(conn, p, "2025-12-30")[1].holdings[0].mark
        inst = portfolio_repo.instruments(conn, p.id)[0]
        assert inst.price_series_id
        prior = next(
            o
            for o in market_repo.observations(conn, inst.price_series_id, as_of=TODAY)
            if o.id == mark.observation_id
        )
        with transaction(conn):
            market_repo.record_observation(
                conn,
                replace(
                    prior,
                    id="",
                    value_text="131",
                    released="2025-12-30",
                    reason="Synthetic correction",
                ),
                as_of=TODAY,
                revise=True,
            )
        assert svc.build_valuation(conn, p, "2025-12-30")[1].nav.value == 2338
        assert portfolio_repo.snapshots(conn, p.id)[0] == snap
        current_events = portfolio_repo.events(conn, p.id)
    backup = create_backup(
        ws.db_path,
        tmp_path / "backup",
        workspace_kind="demo",
        workspace_id=ws.manifest.workspace_id,
        documents_dir=ws.path / "documents",
    )
    restored = restore_backup(backup, tmp_path / "restore")
    with closing(connect(restored, create=False)) as conn:
        assert portfolio_repo.events(conn, p.id) == current_events
        assert portfolio_repo.snapshots(conn, p.id)[0] == snap
        assert svc.build_valuation(conn, p, "2025-12-30")[1].nav.value == 2338


def test_schema_upgrade_rollback_and_actual_isolation(tmp_path):
    db = tmp_path / "v8.db"
    migrate(db, migrations=[m for m in load_migrations() if m.version <= 8])
    with closing(connect(db, create=False)) as conn:
        with transaction(conn):
            conn.execute("INSERT INTO setting(key,value) VALUES ('keep','yes')")
        with pytest.raises(DatabaseError):
            migrate(db, fail_at_version=9)
        assert current_user_version(conn) == 8
        assert conn.execute("SELECT value FROM setting WHERE key='keep'").fetchone()[0] == "yes"
    assert migrate(db, migrations=[m for m in load_migrations() if m.version <= 9]) == 9
    assert migrate(db) == 10
    actual = open_or_create_workspace(
        AppPaths(data_root=tmp_path / "actual", config_root=tmp_path / "config2"), "real"
    )
    with closing(connect(actual.db_path, create=False)) as conn:
        assert portfolio_repo.list_portfolios(conn) == []
        with pytest.raises(ValueError, match="workspace"), transaction(conn):
            portfolio_repo.create_portfolio(
                conn, Portfolio("bad", "bad", "demo", "acct", "XTS", "r")
            )
