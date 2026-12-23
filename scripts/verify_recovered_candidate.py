"""Focused recovery check using synthetic data; not a replacement for the full suite."""
from __future__ import annotations

import sqlite3
import tempfile
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from vanguard import __version__
from vanguard.application.demo_opportunity import demo_comparison
from vanguard.application.opportunity import freeze
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.engine.opportunity import evaluate
from vanguard.domain.engine.registry import REGISTRY_VERSION
from vanguard.domain.engine.trace import deserialize_trace
from vanguard.infrastructure.db import connect
from vanguard.infrastructure.migrations import SCHEMA_VERSION
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import opportunity_repo, trace_repo


def main() -> None:
    assert (__version__, SCHEMA_VERSION, REGISTRY_VERSION) == ("0.10.0rc1", 12, "1.6.0")
    comparison = demo_comparison()
    evaluation = evaluate(comparison)
    assert len(evaluation.rows) == 15
    stock = next(r for r in evaluation.rows if r.asset_id == "stock" and r.scenario == "Base")
    gold = next(r for r in evaluation.rows if r.asset_id == "gold" and r.scenario == "Base")
    relative = next(r for r in evaluation.relative if r.scenario == "Base")
    assert stock.quantity == Decimal(10)
    assert stock.terminal == Decimal(1200)
    assert stock.hpr == Decimal("0.20")
    assert gold.terminal == Decimal(1070)
    assert gold.hpr == Decimal("0.07")
    assert relative.spread == Decimal(13)
    for result in evaluation.rows:
        for trace in result.traces:
            assert deserialize_trace(trace.canonical_json()).digest == trace.digest
    print("PASS: synthetic equal-budget scenarios, exact returns, spread and trace round-trip")

    with tempfile.TemporaryDirectory(prefix="vanguard-recovery-") as directory:
        root = Path(directory)
        paths = AppPaths(root / "data", root / "config")
        demo = open_or_create_workspace(paths, "demo")
        real = open_or_create_workspace(paths, "real")
        assert demo.db_path != real.db_path
        with closing(connect(demo.db_path, create=False)) as conn:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
            trace = stock.traces[0]
            digest = trace_repo.archive(conn, trace)
            assert trace_repo.load_payload(conn, digest) == trace.canonical_json()
            assert trace_repo.archive(conn, trace) == digest
            try:
                conn.execute("UPDATE formula_trace SET metric='tamper' WHERE digest=?", (digest,))
            except sqlite3.IntegrityError:
                pass
            else:
                raise AssertionError("Immutable trace update was not blocked")
            conn.commit()
            snapshot = freeze(conn, comparison)
            assert opportunity_repo.get(conn, snapshot.id).result_sha256 == snapshot.result_sha256
            assert snapshot.revision_no == 1
        with closing(connect(real.db_path, create=False)) as conn:
            assert not opportunity_repo.list_snapshots(conn)
            assert not conn.execute("SELECT digest FROM formula_trace").fetchall()
        print("PASS: schema 12, DB integrity, immutable trace, verified opportunity snapshot, demo/real separation")


if __name__ == "__main__":
    main()
