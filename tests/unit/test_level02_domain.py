"""Unit tests for Level 02 pure domain logic: text normalization, intervals, reconciliation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from vanguard.domain.amount import ValueState
from vanguard.domain.entities import EntityError, intervals_overlap
from vanguard.domain.facts import FactRecord, RevisionStatus
from vanguard.domain.reconciliation import check_balance_sheet, check_cash_flow, reconcile_facts
from vanguard.domain.text_normalize import normalize_search_text


def test_arabic_and_english_normalization() -> None:
    assert normalize_search_text("شركة الأرز النموذجية") == normalize_search_text(
        "شركه الارز النموذجيه"
    )
    assert normalize_search_text("الشَّامِ التِّجَارِيّ") == normalize_search_text("الشام التجاري")
    assert normalize_search_text("  Cedar   MFG  ") == "cedar mfg"


def test_ticker_interval_overlap() -> None:
    assert intervals_overlap("2020-01-01", "2023-12-31", "2023-06-01", None)
    assert intervals_overlap("2020-01-01", None, "2024-01-01", None)
    assert not intervals_overlap("2020-01-01", "2023-12-31", "2024-01-01", None)
    with pytest.raises(EntityError):
        intervals_overlap("2025-01-01", "2024-01-01", "2024-01-01", None)


def test_reconciliation_g001_g002_g003() -> None:
    # G001 exact balance
    c1 = check_balance_sheet(assets="1000", liabilities="400", equity="600", tolerance="0")
    assert c1.status is RevisionStatus.READY
    assert c1.difference == Decimal(0)

    # G002 rounding tolerance 0.01
    c2_ok = check_balance_sheet(assets="1000.01", liabilities="400", equity="600", tolerance="0.01")
    assert c2_ok.status is RevisionStatus.READY
    c2_strict = check_balance_sheet(
        assets="1000.01", liabilities="400", equity="600", tolerance="0"
    )
    assert c2_strict.status is RevisionStatus.BLOCKED
    c2_big = check_balance_sheet(assets="1005", liabilities="400", equity="600", tolerance="0.01")
    assert c2_big.status is RevisionStatus.BLOCKED
    assert c2_big.difference == Decimal(5)

    # G003 cash flow reconciliation
    cf_ok = check_cash_flow(
        opening="100",
        cfo="50",
        cfi="-30",
        cff="10",
        other="0",
        reported_end="130",
        tolerance="0.01",
    )
    assert cf_ok.status is RevisionStatus.READY
    cf_bad = check_cash_flow(
        opening="100",
        cfo="50",
        cfi="-30",
        cff="10",
        other="0",
        reported_end="155",
        tolerance="0.01",
    )
    assert cf_bad.status is RevisionStatus.BLOCKED
    assert cf_bad.difference == Decimal(-25)


def test_missing_never_treated_as_zero_and_mixed_currency_blocked() -> None:
    # Missing equity -> Draft, not silently 0
    c_miss = check_balance_sheet(assets="1000", liabilities="1000", equity=None, tolerance="0")
    assert c_miss.status is RevisionStatus.DRAFT

    # Explicit zero equity -> Ready when assets == liabilities
    c_zero = check_balance_sheet(assets="1000", liabilities="1000", equity="0", tolerance="0")
    assert c_zero.status is RevisionStatus.READY

    # Mixed currency facts -> Blocked
    f1 = FactRecord(
        id="f1",
        revision_id="r1",
        account_id="total_assets",
        raw_label="Total Assets",
        value_text="100",
        value_state=ValueState.VERIFIED,
        scale=1,
        currency="USD",
        denomination="",
        source_id="d1",
        source_locator="p.1",
    )
    f2 = FactRecord(
        id="f2",
        revision_id="r1",
        account_id="total_liabilities",
        raw_label="Total Liabilities",
        value_text="40",
        value_state=ValueState.VERIFIED,
        scale=1,
        currency="EUR",
        denomination="",
        source_id="d1",
        source_locator="p.1",
    )
    status, checks = reconcile_facts([f1, f2], tolerance=Decimal(0))
    assert status is RevisionStatus.BLOCKED
    assert any(c.check_id == "FS.CURRENCY" and c.status is RevisionStatus.BLOCKED for c in checks)
