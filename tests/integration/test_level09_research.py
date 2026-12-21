import json
from contextlib import closing
from dataclasses import replace
from decimal import Decimal

import pytest
from PySide6.QtWidgets import QApplication

from vanguard.application import portfolio as pf
from vanguard.application import research as svc
from vanguard.application.academy import submit_exercise
from vanguard.application.academy_paths import Review, get_review, save_review
from vanguard.application.dashboard import build_dashboard
from vanguard.application.financials import build_financials_view
from vanguard.application.workspaces import open_or_create_workspace
from vanguard.domain.research import EvidenceRef, ThesisInput
from vanguard.infrastructure.backup import create_backup, restore_backup
from vanguard.infrastructure.db import DatabaseError, connect, transaction
from vanguard.infrastructure.migrations import current_user_version, load_migrations, migrate
from vanguard.infrastructure.paths import AppPaths
from vanguard.infrastructure.repositories import portfolio_repo
from vanguard.infrastructure.repositories import research_repo as repo

ASOF = "2025-12-30"


@pytest.fixture()
def workspace(tmp_path):
    return open_or_create_workspace(
        AppPaths(data_root=tmp_path / "data", config_root=tmp_path / "config"), "demo"
    )


def record(kind, subject, refs, **kwargs):
    return ThesisInput(
        kind,
        subject,
        "Synthetic thesis",
        "Test analyst",
        ASOF,
        "2026-01-30",
        "Independent synthetic analysis",
        section1="Business or mandate",
        section2="Evidence and quality",
        section3="Method and cases",
        limitations="Synthetic example; uncertainty remains",
        conclusion="No view",
        triggers="Review when source is revised",
        evidence=tuple(refs),
        **kwargs,
    )


def test_portfolio_version_pdf_csv_and_restore(workspace, tmp_path):
    app = QApplication.instance() or QApplication([])
    assert app
    with closing(connect(workspace.db_path, create=False)) as conn:
        p = portfolio_repo.list_portfolios(conn)[0]
        with transaction(conn):
            snap = pf.freeze_report(conn, p, "2025-12-27", ASOF)
            inp = record(
                "portfolio", p.id, [EvidenceRef("portfolio", snap.id, "For", "Verified mark")]
            )
            v = svc.save_version(conn, inp, draft=False)
            svc.freeze_artifacts(conn, v)
        assert v.status == "Qualified"  # counterevidence and unavailable risk metrics disclosed
        data = v.data()
        nav = next(
            t for t in data["evidence"][0]["data"]["snapshot"]["traces"] if t["metric"] == "PF.NAV"
        )
        assert nav["value"] == "2329"
        files = repo.artifacts(conn, v)
        assert files["pdf"].startswith(b"%PDF")
        assert b"2329" in files["csv"]
        assert json.loads(files["json"]) == v.data()
        out = svc.export_bundle(conn, v, tmp_path)
        assert (out / "research.pdf").read_bytes() == files["pdf"]
        from PySide6.QtPdf import QPdfDocument

        pdf = QPdfDocument()
        assert pdf.load(str(out / "research.pdf")) == QPdfDocument.Error.None_
        assert pdf.pageCount() >= 2
        pdf.close()
        manifest = json.loads((out / "manifest.json").read_text())
        assert manifest["artifacts"]["research.pdf"] == repo.digest(files["pdf"])
        with pytest.raises(FileExistsError):
            svc.export_bundle(conn, v, tmp_path)
        with pytest.raises(ValueError, match="Revision reason"), transaction(conn):
            svc.save_version(conn, inp, draft=True, thesis_id=v.thesis_id)
        with transaction(conn):
            revised = svc.save_version(
                conn,
                replace(inp, revision_reason="New conclusion", conclusion="Revised"),
                draft=True,
                thesis_id=v.thesis_id,
            )
            svc.freeze_artifacts(conn, revised)
        assert revised.version_no == 2
        assert repo.get(conn, v.id) == v and repo.artifacts(conn, v) == files
        assert "Synthetic example" in files["json"].decode()
    backup = create_backup(
        workspace.db_path,
        tmp_path / "backup",
        workspace_kind="demo",
        workspace_id=workspace.manifest.workspace_id,
        documents_dir=workspace.path / "documents",
    )
    restored = restore_backup(backup, tmp_path / "restore")
    with closing(connect(restored, create=False)) as conn:
        assert repo.get(conn, v.id) == v and repo.artifacts(conn, v) == files


def test_corporate_and_bank_statement_evidence(workspace):
    with closing(connect(workspace.db_path, create=False)) as conn:
        for kind in ("equity", "bank"):
            subject = svc.subjects(conn, kind)[0]
            options = svc.options(conn, kind, subject.id)
            assert all(e.kind in svc.ALLOWED[kind] for e in options)
            statements = [o for o in options if o.kind == "statement"]
            assert statements
            candidate = statements[-1]
            inp = record(
                kind, subject.id, [EvidenceRef(candidate.kind, candidate.record_id, "Context")]
            )
            # Use explicit current coverage for the synthetic records; sources with later dates
            # must not be used in a past report.
            inp = replace(inp, coverage_date="2026-12-21", review_date="2027-01-21")
            view = svc.preview(conn, inp, draft=True)
            data = view["evidence"][0]["data"]
            assert data["record"]["issuer_id"] == subject.id
            assert data["facts"]
            assert all("source_locator" in f for f in data["facts"])
            assert view["workspace_kind"] == "demo"
        corporate = svc.subjects(conn, "equity")[0]
        bank = svc.subjects(conn, "bank")[0]
        bank_ref = next(o for o in svc.options(conn, "bank", bank.id) if o.kind == "statement")
        with pytest.raises(ValueError, match="subject"):
            svc.preview(
                conn,
                record("equity", corporate.id, [EvidenceRef("statement", bank_ref.record_id)]),
                draft=True,
            )
        run = build_financials_view(conn, corporate.id, persist_run=True)
        inp = replace(
            record("equity", corporate.id, [EvidenceRef("calculation", run.run_id)]),
            coverage_date="2026-12-21",
            review_date="2027-01-21",
        )
        data = svc.preview(conn, inp, draft=True)
        assert data["evidence"][0]["data"]["dependencies"]["calculation_results"]


def test_macro_and_credit_subject_selection_and_price_stale(workspace):
    with closing(connect(workspace.db_path, create=False)) as conn:
        subject = next(s for s in svc.subjects(conn, "macro") if svc.options(conn, "macro", s.id))
        opts = svc.options(conn, "macro", subject.id)
        option = opts[-1]
        inp = record("macro", subject.id, [EvidenceRef(option.kind, option.record_id, "For")])
        inp = replace(inp, coverage_date="2026-12-21", review_date="2027-01-21")
        report = svc.preview(conn, inp, draft=True)
        assert report["evidence"][0]["data"]["series"]["id"] == subject.id
        corp = svc.subjects(conn, "equity")[0]
        price = next(
            o for o in svc.options(conn, "equity", corp.id) if o.kind == "market_observation"
        )
        inp = replace(
            record("equity", corp.id, [EvidenceRef(price.kind, price.record_id)]),
            coverage_date="2026-12-21",
            review_date="2027-01-21",
        )
        with pytest.raises(ValueError, match="Critical"):
            svc.preview(conn, inp, draft=False)
        assert svc.preview(conn, inp, draft=True)["evidence"][0]["status"] == "Blocked"
        assert svc.subjects(conn, "credit")


def test_dashboard_and_learning_isolation(workspace, tmp_path):
    with closing(connect(workspace.db_path, create=False)) as conn:
        p = portfolio_repo.list_portfolios(conn)[0]
        result = build_dashboard(conn, start="2025-12-27", as_of=ASOF, portfolio_id=p.id)
        assert len(result.coverage) == 2
        assert result.portfolio.nav == Decimal(2329)
        assert result.portfolio.twr == Decimal(".1645")
        stale = build_dashboard(conn, start="2025-12-27", as_of="2026-01-15", portfolio_id=p.id)
        assert stale.portfolio.nav is None
        before = conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0]
        chk, progress = submit_exercise(conn, "FS.ROE", "NaN")
        assert not chk.correct and progress.attempts == 1
        save_review(conn, "FS.ROE", Review(3, "Practice again", "2027-01-12"))
        assert get_review(conn, "FS.ROE").notes == "Practice again"
        assert conn.execute("SELECT COUNT(*) FROM academy_attempt").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM fact").fetchone()[0] == before
    actual = open_or_create_workspace(
        AppPaths(data_root=tmp_path / "real", config_root=tmp_path / "realconfig"), "real"
    )
    with closing(connect(actual.db_path, create=False)) as conn:
        assert not repo.versions(conn)
        assert not svc.subjects(conn, "equity")
        assert not build_dashboard(conn, start=ASOF, as_of=ASOF).coverage
        assert conn.execute("SELECT COUNT(*) FROM academy_attempt").fetchone()[0] == 0


def test_migration_9_10_safe_rollback(tmp_path):
    db = tmp_path / "v9.db"
    migrate(db, migrations=[m for m in load_migrations() if m.version <= 9])
    with closing(connect(db, create=False)) as conn:
        conn.execute("INSERT INTO setting VALUES ('preserve','value')")
        with pytest.raises(DatabaseError):
            migrate(db, fail_at_version=10)
        assert current_user_version(conn) == 9
        assert (
            conn.execute("SELECT value FROM setting WHERE key='preserve'").fetchone()[0] == "value"
        )
    assert migrate(db) == 10


def test_bank_and_credit_model_run_attachments(workspace):
    from vanguard.application.bank_stress import run_demo_stress_suite
    from vanguard.application.bank_valuation import run_demo_bank_valuation
    from vanguard.application.credit import build_credit_workspace, persist_credit_run

    with closing(connect(workspace.db_path, create=False)) as conn:
        bank = svc.subjects(conn, "bank")[0]
        run_demo_stress_suite(conn, bank.id, persist=True)
        run_demo_bank_valuation(conn, bank.id, persist=True)
        opts = svc.options(conn, "bank", bank.id)
        picked = [
            next(o for o in opts if o.kind == kind) for kind in ("bank_stress", "bank_valuation")
        ]
        inp = replace(
            record("bank", bank.id, [EvidenceRef(o.kind, o.record_id) for o in picked]),
            coverage_date="2026-12-21",
            review_date="2027-01-21",
        )
        data = svc.preview(conn, inp, draft=True)
        assert len(data["evidence"]) == 2
        assert data["evidence"][1]["data"]["dependencies"]["bank_valuation_input"]
        credit = next(s for s in svc.subjects(conn, "credit") if "DEMO-CORP" in s.label)
        b = build_credit_workspace(conn, credit.id)
        run_id = persist_credit_run(conn, b)
        inp = replace(
            record("credit", credit.id, [EvidenceRef("credit", run_id)]),
            coverage_date="2026-12-21",
            review_date="2027-01-21",
        )
        data = svc.preview(conn, inp, draft=True)
        result = json.loads(data["evidence"][0]["data"]["record"]["result_json"])
        assert (
            result["schedule"]["lines"][0]["debt_service"] == "21.00"
            or Decimal(result["schedule"]["lines"][0]["debt_service"]) == 21
        )
        assert result["lending_label"] == "Hypothetical"


def test_dashboard_200_issuer_counts(tmp_path):
    actual = open_or_create_workspace(
        AppPaths(data_root=tmp_path / "real", config_root=tmp_path / "config"), "real"
    )
    with closing(connect(actual.db_path, create=False)) as conn, transaction(conn):
        for i in range(200):
            conn.execute(
                "INSERT INTO issuer(id,code,legal_name_en,sector,reporting_currency,created_at) VALUES (?,?,?,?,?,?)",
                (f"s{i}", f"S{i}", f"Synthetic {i}", "Test", "XTS", "2026-12-21"),
            )
        d = build_dashboard(conn, start=ASOF, as_of=ASOF)
        assert len(d.coverage) == 200 and all(c.stage == "Not started" for c in d.coverage)
