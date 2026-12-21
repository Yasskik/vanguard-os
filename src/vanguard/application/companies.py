"""Application service for Companies, Securities, Ticker History, and Watchlist."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from vanguard.domain.entities import Issuer, IssuerAlias, Security, SecurityIdentifier
from vanguard.infrastructure.repositories import companies_repo as repo


@dataclass(frozen=True)
class IssuerSummary:
    issuer: Issuer
    active_ticker: str
    watchlisted: bool
    aliases: list[IssuerAlias]
    securities: list[tuple[Security, list[SecurityIdentifier]]]


def create_company(
    conn: sqlite3.Connection,
    *,
    code: str,
    name_en: str,
    name_ar: str = "",
    sector: str = "General",
    model_type: str = "corporate",
    fiscal_year_end: str = "12-31",
    default_currency: str = "USD",
    default_basis: str = "as-reported",
    notes: str = "",
    initial_exchange: str | None = None,
    initial_ticker: str | None = None,
    effective_from: str = "2020-01-01",
) -> Issuer:
    issuer = repo.create_issuer(
        conn,
        code=code,
        legal_name_en=name_en,
        legal_name_ar=name_ar,
        sector=sector,
        model_type=model_type,
        fiscal_year_end=fiscal_year_end,
        reporting_currency=default_currency,
        accounting_basis=default_basis,
        notes=notes,
    )
    if name_ar.strip():
        repo.add_alias(conn, issuer.id, name_ar.strip(), language="ar")
    if initial_exchange and initial_ticker:
        sec = repo.create_security(conn, issuer_id=issuer.id)
        repo.add_identifier(
            conn,
            security_id=sec.id,
            exchange=initial_exchange,
            ticker=initial_ticker,
            effective_from=effective_from,
        )
    return issuer


def get_company_summary(conn: sqlite3.Connection, issuer_id: str) -> IssuerSummary:
    issuer = repo.get_issuer(conn, issuer_id)
    aliases = repo.list_aliases(conn, issuer_id)
    secs = repo.list_securities(conn, issuer_id)
    sec_pairs = [(s, repo.list_identifiers(conn, s.id)) for s in secs]
    return IssuerSummary(
        issuer=issuer,
        active_ticker=repo.active_ticker_for_issuer(conn, issuer_id),
        watchlisted=repo.is_watchlisted(conn, issuer_id),
        aliases=aliases,
        securities=sec_pairs,
    )


def record_ticker_rename(
    conn: sqlite3.Connection,
    *,
    security_id: str,
    exchange: str,
    new_ticker: str,
    effective_from: str,
) -> SecurityIdentifier:
    """Rename a security's ticker by closing the prior interval and opening a new one."""
    return repo.add_identifier(
        conn,
        security_id=security_id,
        exchange=exchange,
        ticker=new_ticker,
        effective_from=effective_from,
        close_previous=True,
    )
