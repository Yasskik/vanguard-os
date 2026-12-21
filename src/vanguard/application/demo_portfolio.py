"""Golden synthetic demo portfolio. Never seed a real workspace."""

from __future__ import annotations

import sqlite3

from vanguard.domain.engine.portfolio import Event, Instrument, Portfolio
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import companies_repo, market_repo, portfolio_repo


def seed_demo_portfolio(conn: sqlite3.Connection) -> None:
    if portfolio_repo.workspace_kind(conn) != "demo" or portfolio_repo.list_portfolios(conn):
        return
    issuer = companies_repo.get_issuer_by_code(conn, "DEMO-CORP")
    if issuer is None:
        return
    securities = companies_repo.list_securities(conn, issuer.id)
    if not securities:
        return
    sec = securities[0]
    prices = [s for s in market_repo.list_series(conn, security_id=sec.id) if s.kind == "price"]
    if len(prices) != 1:
        return
    with transaction(conn):
        pf = portfolio_repo.create_portfolio(
            conn,
            Portfolio(
                "demo-pf",
                "Synthetic cash-equity portfolio",
                "demo",
                "DEMO-ACCOUNT",
                "XTS",
                "demo-regime",
            ),
        )
        portfolio_repo.register_instrument(
            conn, Instrument(pf.id, sec.id, "equity", "XTS", "demo-regime", prices[0].id)
        )
        source = "Synthetic educational golden case G024–G026; no actual trades"
        for e in [
            Event(
                "demo-pf-opening",
                pf.id,
                "2025-12-27",
                1,
                "opening_cash",
                "XTS",
                "demo-regime",
                amount_text="2000",
                source=source,
            ),
            Event(
                "demo-pf-buy-1",
                pf.id,
                "2025-12-28",
                1,
                "buy",
                "XTS",
                "demo-regime",
                sec.id,
                "10",
                "100",
                fee_text="10",
                source=source,
            ),
            Event(
                "demo-pf-buy-2",
                pf.id,
                "2025-12-29",
                1,
                "buy",
                "XTS",
                "demo-regime",
                sec.id,
                "5",
                "120",
                fee_text="5",
                source=source,
            ),
            Event(
                "demo-pf-sell",
                pf.id,
                "2025-12-30",
                1,
                "sell",
                "XTS",
                "demo-regime",
                sec.id,
                "6",
                "130",
                fee_text="6",
                source=source,
            ),
        ]:
            portfolio_repo.post_event(conn, e, today="2026-12-21")
        portfolio_repo.add_reconciliation(
            conn,
            portfolio_repo.Reconciliation(
                "demo-pf-recon-cash",
                pf.id,
                "2025-12-30",
                "cash",
                "XTS",
                "demo-regime",
                "1159",
                source,
            ),
            today="2026-12-21",
        )
        portfolio_repo.add_reconciliation(
            conn,
            portfolio_repo.Reconciliation(
                "demo-pf-recon-shares", pf.id, "2025-12-30", "holding", sec.id, "", "9", source
            ),
            today="2026-12-21",
        )
