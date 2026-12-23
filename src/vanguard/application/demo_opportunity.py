"""Explicit synthetic forward comparison. Never load these numbers into an actual workspace."""

from decimal import Decimal as D

from vanguard.domain.engine.opportunity import (
    SCENARIOS,
    Asset,
    CashFlow,
    Comparison,
    Input,
    Scenario,
)

ASOF = "2025-12-31"
START = "2026-01-01"
END = "2027-01-01"


def q(
    value: str | None, source: str = "Synthetic teaching assumption; not a current market quotation"
) -> Input:
    return Input(D(value) if value is not None else None, source, ASOF)


def demo_comparison() -> Comparison:
    def scenarios(
        prices: tuple[str | None, ...], *, fee: str = "0", income: bool = False, cash: bool = False
    ) -> tuple[Scenario, ...]:
        return tuple(
            Scenario(
                name,
                q(price),
                q(fee),
                q("0"),
                cashflows=(
                    (CashFlow("2026-07-01", "Income", "Synthetic dividend", q("5"), "Per unit"),)
                    if income
                    else ()
                ),
                term_interest=q("0") if cash else None,
            )
            for name, price in zip(SCENARIOS, prices, strict=True)
        )

    def asset(
        key: str,
        kind: str,
        name: str,
        unit: str,
        entry: str,
        prices: tuple[str | None, ...],
        **kw: object,
    ) -> Asset:
        # All values are illustrative, including hypothetical availability.
        return Asset(
            key,
            name,
            kind,
            "XTS",
            "synthetic-base",
            unit,
            D(1) if kind != "Cash" else D("0.01"),
            "Verified available",
            "Synthetic assumed access for classroom arithmetic only",
            "Scenario uncertainty, liquidity and transaction costs; not actual investment access",
            q(entry),
            q("0"),
            q("0"),
            None,
            scenarios(
                prices,
                fee="30" if kind == "Silver" else "0",
                income=kind == "Equity",
                cash=kind == "Cash",
            ),
            purity=D("0.999") if kind in ("Gold", "Silver") else None,
            face=q("1040") if kind == "Treasury bill" else None,
            maturity=END if kind == "Treasury bill" else "",
            coupon_note="Discount bill; no coupon, redemption only at maturity"
            if kind == "Treasury bill"
            else "",
            schedule_confirmed=kind == "Treasury bill",
        )

    assets = (
        asset(
            "stock",
            "Equity",
            "Illustrative researched equity",
            "share",
            "100",
            ("80", "115", "130"),
        ),
        asset("gold", "Gold", "Physical gold (synthetic)", "gram", "100", ("95", "107", "120")),
        asset(
            "silver", "Silver", "Physical silver (synthetic)", "gram", "100", ("90", "109", "130")
        ),
        asset(
            "bill",
            "Treasury bill",
            "Illustrative maturity-matched bill",
            "bill",
            "1000",
            (None, None, None),
        ),
        asset("cash", "Cash", "Base-currency cash", "currency unit", "1", (None, None, None)),
    )
    return Comparison(
        "Synthetic opportunity comparison",
        ASOF,
        START,
        END,
        "XTS",
        "synthetic-base",
        D(1000),
        assets,
        (q("0.05"), q("0.05"), q("0.05")),
        "gold",
        "stock",
        "No view — synthetic educational scenario only",
    )
