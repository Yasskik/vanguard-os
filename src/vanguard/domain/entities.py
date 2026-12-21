"""Domain entities for Companies: Issuer, Security, Identifier history. Pure domain."""

from __future__ import annotations

from dataclasses import dataclass


class EntityError(ValueError):
    """Domain validation error for issuers or securities."""


@dataclass(frozen=True)
class Issuer:
    id: str
    code: str | None
    legal_name_en: str
    legal_name_ar: str
    sector: str
    model_type: str
    domicile: str
    listing_status: str
    fiscal_year_end: str
    reporting_framework: str
    reporting_currency: str
    accounting_basis: str
    notes: str
    created_at: str
    archived_at: str | None = None

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None


@dataclass(frozen=True)
class IssuerAlias:
    id: str
    issuer_id: str
    alias: str
    alias_norm: str
    language: str


@dataclass(frozen=True)
class Security:
    id: str
    issuer_id: str
    share_class: str
    isin: str | None
    nominal_value: str | None
    listing_date: str | None
    archived_at: str | None
    created_at: str


@dataclass(frozen=True)
class SecurityIdentifier:
    id: str
    security_id: str
    exchange: str
    ticker: str
    effective_from: str
    effective_to: str | None = None


def intervals_overlap(
    start_a: str,
    end_a: str | None,
    start_b: str,
    end_b: str | None,
) -> bool:
    """Return True if two ISO date intervals [start, end] overlap (None = open-ended)."""
    if end_a is not None and start_a > end_a:
        raise EntityError(f"effective_from {start_a} is after effective_to {end_a}")
    if end_b is not None and start_b > end_b:
        raise EntityError(f"effective_from {start_b} is after effective_to {end_b}")
    # A ends strictly before B starts?
    if end_a is not None and end_a < start_b:
        return False
    # B ends strictly before A starts?
    return not (end_b is not None and end_b < start_a)
