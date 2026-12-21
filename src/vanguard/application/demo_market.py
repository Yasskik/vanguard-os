"""Small labelled synthetic observations; seed demo only; never overwrite revisions."""

from __future__ import annotations

import sqlite3

from vanguard.domain.engine.market import Observation, Series
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import companies_repo, market_repo


def seed_demo_market(conn: sqlite3.Connection) -> None:
    if market_repo.list_series(conn):
        return
    with transaction(conn):

        def add(series: Series, data: list[tuple[str, str, str]]) -> None:
            definition = market_repo.create_series(conn, series)
            for observed, released, value in data:
                market_repo.record_observation(
                    conn,
                    Observation(
                        "",
                        definition.id,
                        observed,
                        released,
                        value,
                        1,
                        "Synthetic educational observation — not a real listing",
                        True,
                    ),
                    as_of="2026-12-21",
                )

        for code, prices, eps, book, dps, shares in [
            ("DEMO-CORP", ["130", "132"], "12", "80", "3", "10"),
            ("DEMO-BANK", ["98", "100"], "8", "65", "2", "25"),
        ]:
            issuer = companies_repo.get_issuer_by_code(conn, code)
            if issuer is None:
                continue
            securities = companies_repo.list_securities(conn, issuer.id)
            if not securities:
                continue
            security = securities[0]
            for kind, unit, frequency, values in [
                (
                    "price",
                    "XTS/share",
                    "daily",
                    [
                        ("2025-12-30", "2025-12-30", prices[0]),
                        ("2025-12-31", "2025-12-31", prices[1]),
                    ],
                ),
                ("shares", "shares", "daily", [("2025-12-31", "2025-12-31", shares)]),
                ("volume", "shares", "daily", [("2025-12-31", "2025-12-31", "100")]),
                ("eps", "XTS/share", "annual", [("2024-12-31", "2025-03-15", eps)]),
                ("bvps", "XTS/share", "annual", [("2024-12-31", "2025-03-15", book)]),
                ("dps", "XTS/share", "annual", [("2024-12-31", "2025-03-15", dps)]),
            ]:
                add(
                    Series(
                        "",
                        f"{code} {kind}",
                        kind,
                        "Synthetic close" if kind == "price" else f"Synthetic reported {kind}",
                        frequency,
                        "Fictional market",
                        unit,
                        currency="XTS" if unit != "shares" else "",
                        denomination="demo-regime" if unit != "shares" else "",
                        security_id=security.id,
                        market="DEMO close",
                        basis="unadjusted",
                    ),
                    values,
                )
        add(
            Series(
                "",
                "Demo FX • B per A",
                "fx",
                "Synthetic research conversion",
                "daily",
                "Fictional",
                "TEST_B/TEST_A",
                quote_base="TEST_A",
                quote_counter="TEST_B",
                purpose="research",
                quote_base_regime="demo-A",
                quote_counter_regime="demo-B",
            ),
            [("2025-12-31", "2025-12-31", "2")],
        )
        add(
            Series(
                "",
                "Demo CPI • 2024=100",
                "cpi",
                "Synthetic annual consumer price index",
                "annual",
                "Fictional",
                "index points",
                index_base="2024=100",
            ),
            [("2024-12-31", "2025-01-15", "100"), ("2025-12-31", "2026-01-15", "120")],
        )
        add(
            Series(
                "",
                "Demo policy rate",
                "interest",
                "Synthetic illustrative rate",
                "annual",
                "Fictional",
                "fraction",
            ),
            [("2025-12-31", "2025-12-31", "0.1")],
        )
