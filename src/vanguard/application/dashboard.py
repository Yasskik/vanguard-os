"""Read-only command center. No copied financial balances or mixed-currency totals."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from vanguard.application import portfolio as pf
from vanguard.domain.engine.market import iso_day
from vanguard.domain.engine.portfolio import CalculationTrace
from vanguard.infrastructure.repositories import market_repo, portfolio_repo


@dataclass(frozen=True)
class Coverage:
    issuer_id: str
    name: str
    sector: str
    stage: str
    unresolved: int


@dataclass(frozen=True)
class Attention:
    title: str
    detail: str
    route: str
    record_id: str


@dataclass(frozen=True)
class PortfolioSummary:
    id: str
    as_of: str
    start: str
    currency: str
    nav: Decimal | None
    covered: Decimal
    cash: Decimal | None
    twr: Decimal | None
    status: str
    issues: tuple[str, ...]
    sectors: tuple[tuple[str, Decimal], ...]
    traces: tuple[CalculationTrace, ...] = ()


@dataclass(frozen=True)
class Dashboard:
    coverage: tuple[Coverage, ...]
    attention: tuple[Attention, ...]
    portfolio: PortfolioSummary | None


def build_dashboard(
    conn: sqlite3.Connection, *, as_of: str, start: str, portfolio_id: str = ""
) -> Dashboard:
    iso_day(as_of)
    if iso_day(start) > iso_day(as_of):
        raise ValueError("Start must not follow as-of date")
    coverage: list[Coverage] = []
    attention: list[Attention] = []
    # Current active statement revisions and current thesis versions, not a purported historical view.
    issuers = conn.execute(
        "SELECT id,code,legal_name_en,sector FROM issuer WHERE archived_at IS NULL ORDER BY code,id"
    ).fetchall()
    for issuer in issuers:
        iid = issuer["id"]
        revisions = conn.execute(
            """SELECT r.id,r.status FROM statement_revision r JOIN period p ON p.id=r.period_id
                             WHERE p.issuer_id=? AND r.status!='Superseded' ORDER BY p.period_end DESC,r.revision_no DESC""",
            (iid,),
        ).fetchall()
        checks = conn.execute(
            """SELECT v.message,v.status,v.severity,r.id FROM validation_result v
                             JOIN statement_revision r ON r.id=v.revision_id JOIN period p ON p.id=r.period_id
                             WHERE p.issuer_id=? AND r.status!='Superseded' AND lower(v.severity)='critical'
                             AND lower(v.status) NOT IN ('pass','passed','ready','ok')""",
            (iid,),
        ).fetchall()
        bad = sum(r["status"] in ("Draft", "Blocked") for r in revisions)
        unverified = conn.execute(
            """SELECT COUNT(*) FROM fact f JOIN statement_revision r ON r.id=f.revision_id
                                  JOIN period p ON p.id=r.period_id WHERE p.issuer_id=? AND r.status!='Superseded'
                                  AND f.value_state IN ('Entered','Review','Invalid')""",
            (iid,),
        ).fetchone()[0]

        stale = conn.execute(
            "SELECT COUNT(*) FROM stale_marker WHERE issuer_id=? AND resolved_at IS NULL", (iid,)
        ).fetchone()[0]
        thesis = conn.execute(
            """SELECT v.* FROM thesis_version v JOIN thesis t ON t.id=v.thesis_id
                           WHERE t.subject_id=? AND t.kind IN ('equity','bank','credit')
                           AND v.version_no=(SELECT MAX(x.version_no) FROM thesis_version x WHERE x.thesis_id=t.id)
                           ORDER BY v.created_at DESC LIMIT 1""",
            (iid,),
        ).fetchone()
        docs = conn.execute(
            """SELECT COUNT(DISTINCT d.id) FROM source_document d LEFT JOIN document_link l
                             ON l.document_id=d.id WHERE d.issuer_id=? OR l.issuer_id=?""",
            (iid, iid),
        ).fetchone()[0]
        stage = (
            "Not started"
            if not revisions and not docs
            else "Collecting"
            if not revisions
            else "Validating"
            if bad or checks or stale or unverified
            else "Thesis draft"
            if thesis and thesis["status"] == "Draft"
            else "Thesis frozen"
            if thesis
            else "Analyzing"
        )
        name = issuer["code"] or issuer["legal_name_en"]
        coverage.append(
            Coverage(iid, name, issuer["sector"], stage, len(checks) + bad + stale + unverified)
        )
        for c in checks:
            attention.append(Attention(f"{name}: critical check", c["message"], "Data Desk", iid))
        if unverified:
            attention.append(
                Attention(
                    f"{name}: source quality",
                    f"{unverified} Entered/Review/Invalid fact(s)",
                    "Data Desk",
                    iid,
                )
            )
        if bad:
            attention.append(
                Attention(
                    f"{name}: revisions", f"{bad} Draft/Blocked revision(s)", "Data Desk", iid
                )
            )
        if stale:
            attention.append(
                Attention(
                    f"{name}: stale models",
                    f"{stale} unresolved stale marker(s)",
                    "Financials",
                    iid,
                )
            )
    for row in conn.execute("""SELECT s.issuer_id, s.name, COUNT(*) AS n FROM assumption a
                             JOIN scenario_revision sr ON sr.id=a.scenario_revision_id JOIN scenario s ON s.id=sr.scenario_id
                             WHERE sr.revision_no=(SELECT MAX(x.revision_no) FROM scenario_revision x WHERE x.scenario_id=s.id)
                             AND trim(a.source_or_rationale)='' GROUP BY s.id"""):
        attention.append(
            Attention(
                "Unsourced assumptions",
                f"{row['name']} · {row['n']} assumption(s)",
                "Financials",
                row["issuer_id"],
            )
        )
    for s in market_repo.list_series(conn):
        if s.kind != "price":
            continue
        rows = market_repo.observations(conn, s.id, as_of=as_of)
        latest = rows[-1] if rows else None
        if (
            not latest
            or not latest.verified
            or latest.value_text is None
            or (iso_day(as_of) - iso_day(latest.observed)).days > 7
        ):
            attention.append(
                Attention(
                    "Price coverage",
                    f"{s.name}: missing, unverified or stale as of {as_of}",
                    "Screener",
                    "",
                )
            )
    today = date.today().isoformat()
    for r in conn.execute(
        """SELECT v.id,v.title,v.review_date FROM thesis_version v
                           WHERE v.version_no=(SELECT MAX(x.version_no) FROM thesis_version x WHERE x.thesis_id=v.thesis_id)
                           AND v.review_date<=? ORDER BY v.review_date""",
        (today,),
    ):
        attention.append(
            Attention(
                "Thesis review due", f"{r['title']} · {r['review_date']}", "Research", r["id"]
            )
        )
    summary = None
    if portfolio_id:
        portfolio = portfolio_repo.get_portfolio(conn, portfolio_id)
        ledger, val = pf.build_valuation(conn, portfolio, as_of)
        twr = pf.performance(conn, portfolio, start, as_of) if start < as_of else None
        summary = PortfolioSummary(
            portfolio.id,
            as_of,
            start,
            portfolio.base_currency,
            val.nav.value,
            val.covered_amount,
            val.cash_base,
            twr.value if twr else None,
            val.nav.status.value,
            val.issues,
            tuple(
                (x.label, x.value)
                for x in pf.exposures(conn, portfolio, val, ledger)
                if x.dimension == "Sector"
            ),
            (val.nav, *((twr,) if twr else ())),
        )
        for issue in val.issues:
            attention.append(Attention("Portfolio coverage", issue, "Portfolio", portfolio_id))
    return Dashboard(tuple(coverage), tuple(attention), summary)
