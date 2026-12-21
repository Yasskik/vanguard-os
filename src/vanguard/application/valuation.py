"""Corporate valuation application service."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from vanguard.application.forecast import ForecastBundle, ensure_base_scenario
from vanguard.domain.engine.valuation import (
    BridgeItem,
    DcfResult,
    PeerMultiple,
    PriceRef,
    SensitivityHeatmap,
    ShareCount,
    WaccInput,
    build_sensitivity_heatmap,
    run_valuation,
)
from vanguard.infrastructure.repositories import forecast_repo


@dataclass(frozen=True)
class ValuationBundle:
    forecast: ForecastBundle
    valuation_input_id: str
    valuation_run_id: str
    result: DcfResult
    heatmap: SensitivityHeatmap


def demo_valuation_inputs(currency: str = "XTS") -> dict[str, object]:
    """Default owner-entered valuation inputs for DEMO-CORP (synthetic)."""
    return {
        "wacc": Decimal("0.10"),
        "wacc_source": "Owner synthetic assumption for Level 04 demo (not market-derived)",
        "wacc_currency": currency,
        "wacc_basis": "nominal",
        "wacc_date": "2026-12-21",
        "growth": Decimal("0.03"),
        "terminal_method": "gordon",
        "exit_multiple": None,
        "normalize_terminal": False,
        "bridge": [
            BridgeItem("excess_cash", "Excess cash", Decimal(0), "Owner: none split", "2026-12-21"),
            BridgeItem(
                "debt", "Interest-bearing debt", Decimal(230), "FY2025 closing debt", "2025-12-31"
            ),
            BridgeItem("other_claims", "Other claims", Decimal(0), "None", "2026-12-21"),
        ],
        "shares": ShareCount(Decimal(10), "2026-12-21", "Owner manual diluted share count"),
        "price": PriceRef(Decimal(50), "2026-12-01", currency, "Owner manual reference price"),
        "peers": [
            PeerMultiple(
                "Peer-A (synthetic)",
                "EV_EBITDA",
                Decimal("8.5"),
                "2026-11-15",
                currency,
                "Same sector demo peer; included for illustration",
            ),
            PeerMultiple(
                "Peer-B (synthetic)",
                "PE",
                Decimal(12),
                "2026-11-15",
                currency,
                "Included; earnings positive",
                earnings=Decimal(5),
            ),
            PeerMultiple(
                "Peer-C (loss)",
                "PE",
                Decimal(15),
                "2026-11-15",
                currency,
                "Excluded from PE use: negative earnings",
                earnings=Decimal(-2),
            ),
        ],
    }


def run_corporate_valuation(
    conn: sqlite3.Connection,
    issuer_id: str,
    *,
    forecast_bundle: ForecastBundle | None = None,
    wacc: Decimal | None = None,
    wacc_source: str = "",
    wacc_currency: str = "",
    wacc_basis: str = "nominal",
    wacc_date: str = "",
    growth: Decimal | None = None,
    terminal_method: str = "gordon",
    exit_multiple: Decimal | None = None,
    normalize_terminal: bool = False,
    bridge: list[BridgeItem] | None = None,
    shares: ShareCount | None = None,
    price: PriceRef | None = None,
    peers: list[PeerMultiple] | None = None,
    use_demo_defaults: bool = False,
) -> ValuationBundle:
    fb = forecast_bundle or ensure_base_scenario(conn, issuer_id)
    defaults = demo_valuation_inputs(fb.result.currency) if use_demo_defaults else {}

    raw_w = wacc if wacc is not None else defaults.get("wacc")
    raw_g = growth if growth is not None else defaults.get("growth")
    w: Decimal | None = (
        raw_w if isinstance(raw_w, Decimal) or raw_w is None else Decimal(str(raw_w))
    )
    g: Decimal | None = (
        raw_g if isinstance(raw_g, Decimal) or raw_g is None else Decimal(str(raw_g))
    )
    src = wacc_source or str(defaults.get("wacc_source", ""))
    cur = wacc_currency or str(defaults.get("wacc_currency", fb.result.currency))
    basis = wacc_basis or str(defaults.get("wacc_basis", "nominal"))
    wdate = wacc_date or str(defaults.get("wacc_date", ""))
    tm = terminal_method or str(defaults.get("terminal_method", "gordon"))
    raw_em = exit_multiple if exit_multiple is not None else defaults.get("exit_multiple")
    em: Decimal | None = (
        raw_em if isinstance(raw_em, Decimal) or raw_em is None else Decimal(str(raw_em))
    )
    if bridge is not None:
        br: list[BridgeItem] = list(bridge)
    else:
        raw_br = defaults.get("bridge", [])
        br = list(raw_br) if isinstance(raw_br, list) else []
    if shares is not None:
        sh: ShareCount = shares
    else:
        raw_sh = defaults.get("shares")
        sh = raw_sh if isinstance(raw_sh, ShareCount) else ShareCount(None, "", "")
    if price is not None:
        pr: PriceRef | None = price
    else:
        raw_pr = defaults.get("price")
        pr = raw_pr if isinstance(raw_pr, PriceRef) else None
    if peers is not None:
        pe: list[PeerMultiple] = list(peers)
    else:
        raw_pe = defaults.get("peers", [])
        pe = list(raw_pe) if isinstance(raw_pe, list) else []

    result = run_valuation(
        fb.result,
        wacc=WaccInput(w, src, cur, basis, wdate),
        growth=g,
        terminal_method=tm,
        exit_multiple=em,
        normalize_terminal=normalize_terminal,
        bridge_items=br,
        shares=sh,
        price=pr,
        peer_multiples=pe,
        valuation_date=date(2026, 12, 21),
    )

    bridge_json: dict[str, object] = {
        "items": [
            {
                "key": i.key,
                "label": i.label,
                "amount": None if i.amount is None else format(i.amount, "f"),
                "source": i.source,
                "as_of": i.as_of,
                "source_fact_id": i.source_fact_id,
            }
            for i in br
        ]
    }
    vin = forecast_repo.save_valuation_input(
        conn,
        issuer_id=issuer_id,
        scenario_revision_id=fb.revision.id,
        wacc_text=None if result.wacc is None else format(result.wacc, "f"),
        wacc_source=src,
        wacc_currency=cur,
        wacc_basis=basis,
        wacc_date=wdate,
        g_text=None if result.growth is None else format(result.growth, "f"),
        terminal_method=tm,
        exit_multiple_text=None if em is None else format(Decimal(str(em)), "f"),
        normalize_terminal=normalize_terminal,
        bridge_json=bridge_json,
        shares_text=None if sh.shares is None else format(sh.shares, "f"),
        shares_date=sh.as_of or "",
        price_text=None if pr is None or pr.price is None else format(pr.price, "f"),
        price_date=pr.as_of if pr else "",
        price_currency=pr.currency if pr else "",
    )
    vrun = forecast_repo.save_valuation_run(
        conn,
        valuation_input_id=vin,
        forecast_run_id=fb.forecast_run_id,
        result=result,
    )
    conn.commit()

    heatmap = build_sensitivity_heatmap(
        fb.result,
        base_wacc=result.wacc or Decimal("0.10"),
        base_g=result.growth or Decimal("0.03"),
        bridge_items=br,
        shares=sh,
        currency=cur,
        wacc_source=src or "sensitivity",
    )
    return ValuationBundle(fb, vin, vrun, result, heatmap)
