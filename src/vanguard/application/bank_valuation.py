"""Application: bank DDM / residual income / multiples."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal

from vanguard.domain.engine.bank_valuation import (
    BankValuationBundle,
    CostOfEquity,
    DividendForecast,
    RiPeriodInput,
    corporate_fcff_eligible_for_bank,
    run_bank_valuation,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace_adapters import ddm_trace, ri_trace
from vanguard.infrastructure.repositories import bank_repo, trace_repo


@dataclass(frozen=True)
class BankValuationView:
    bundle: BankValuationBundle
    fcff_message: str


def run_demo_bank_valuation(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    persist: bool = True,
) -> BankValuationView:
    """Educational demo: G018 constant DDM and G019 residual income side by side."""
    ke = CostOfEquity(
        rate=Decimal("0.10"),
        source="Educational demo Ke (plan G018/G019) — owner-entered in real use",
        currency="XTS",
        basis="nominal",
        as_of="2025-12-31",
    )
    # G018
    ddm_bundle = run_bank_valuation(
        method="DDM",
        ke=ke,
        currency="XTS",
        dps1=Decimal(5),
        g=Decimal("0.04"),
        valuation_date="2025-12-31",
    )
    # G019
    ri_ke = CostOfEquity(
        rate=Decimal("0.10"),
        source="Educational demo Ke (G019)",
        currency="XTS",
        basis="nominal",
        as_of="2025-12-31",
    )
    ri_bundle = run_bank_valuation(
        method="RI",
        ke=ri_ke,
        currency="XTS",
        opening_book=Decimal(100),
        ri_periods=(
            RiPeriodInput("1", Decimal(15), Decimal(5)),
            RiPeriodInput("2", Decimal("16.5"), Decimal("6.5")),
        ),
        terminal_ri=Decimal(0),
        terminal_assumption="terminal RI = 0 (explicitly assumed)",
        valuation_date="2025-12-31",
    )
    # Combined ALL view for UI
    multi = run_bank_valuation(
        method="ALL",
        ke=ke,
        currency="XTS",
        dps1=Decimal(5),
        g=Decimal("0.04"),
        opening_book=Decimal(100),
        ri_periods=(
            RiPeriodInput("1", Decimal(15), Decimal(5)),
            RiPeriodInput("2", Decimal("16.5"), Decimal("6.5")),
        ),
        terminal_ri=Decimal(0),
        terminal_assumption="terminal RI = 0 (explicitly assumed)",
        dividends=(
            # multi-year example from plan §6.4 also available separately
        ),
        valuation_date="2025-12-31",
    )
    # Prefer showing both goldens in the combined bundle
    from vanguard.domain.engine.bank_valuation import BankValuationBundle as BVB

    bundle = BVB(
        method="ALL",
        status=MetricStatus.READY,
        currency="XTS",
        ddm=ddm_bundle.ddm,
        ri=ri_bundle.ri,
        pb=multi.pb,
        pe=multi.pe,
        fcff_eligible=False,
        fcff_block_reason=multi.fcff_block_reason,
        override_reason="",
        ke_label="cost of equity (Ke)",
        input_hash=multi.input_hash,
        warnings=(
            "Demo uses labelled synthetic educational inputs (G018/G019), not fixture dividends.",
        ),
    )

    fcff_ok, fcff_msg, _ = corporate_fcff_eligible_for_bank()
    assert not fcff_ok

    if persist:
        vid = bank_repo.save_valuation_input(
            conn,
            issuer_id=issuer_id,
            method="ALL",
            ke=ke.rate,
            ke_source=ke.source,
            ke_currency=ke.currency,
            ke_basis=ke.basis,
            ke_date=ke.as_of,
            g=Decimal("0.04"),
            dividend_forecasts=[{"year": "1", "dps": "5"}],
            ri_inputs={
                "opening_book": "100",
                "periods": [
                    {"year": "1", "ni": "15", "div": "5"},
                    {"year": "2", "ni": "16.5", "div": "6.5"},
                ],
                "terminal_ri": "0",
            },
            terminal_assumption="terminal RI = 0 (explicitly assumed)",
        )
        traces = []
        if bundle.ddm is not None:
            traces.append(ddm_trace(bundle.ddm, bundle.currency, bundle.model_version))
        if bundle.ri is not None:
            traces.append(ri_trace(bundle.ri, bundle.currency, bundle.model_version))
        rid = bank_repo.save_valuation_run(
            conn,
            valuation_input_id=vid,
            status=bundle.status.value,
            input_hash=bundle.input_hash,
            result={
                "ddm": str(bundle.ddm.value_per_share) if bundle.ddm else None,
                "ri": str(bundle.ri.value) if bundle.ri else None,
                "fcff_blocked": True,
                "ke_label": bundle.ke_label,
                "formula_trace_digests": sorted({trace_repo.archive(conn, t) for t in traces}),
            },
        )
        for trace in traces:
            trace_repo.link(conn, "bank_valuation", rid, trace)
        conn.commit()

    return BankValuationView(bundle=bundle, fcff_message=fcff_msg)


def run_multiyear_ddm_example() -> BankValuationBundle:
    """Plan §6.4 hand-calc: DPS 5, 5.30, 5.60; Ke 12%; g 4% → 64.492985."""
    ke = CostOfEquity(
        rate=Decimal("0.12"),
        source="Educational multi-year DDM example",
        currency="XTS",
        basis="nominal",
        as_of="2025-12-31",
    )
    return run_bank_valuation(
        method="DDM",
        ke=ke,
        currency="XTS",
        g=Decimal("0.04"),
        dividends=(
            DividendForecast("1", Decimal("5.00")),
            DividendForecast("2", Decimal("5.30")),
            DividendForecast("3", Decimal("5.60")),
        ),
        valuation_date="2025-12-31",
    )
