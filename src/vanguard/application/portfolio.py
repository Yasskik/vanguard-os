"""Portfolio use cases: exact ledger replay, dated marks, performance, reconciliation and export."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
from dataclasses import asdict, dataclass, fields
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

from vanguard.domain.engine.market import age_days, convert_fx, decimal_value, iso_day, usable
from vanguard.domain.engine.portfolio import (
    PRECISION,
    VERSION,
    ZERO,
    CalculationTrace,
    CurrencyKey,
    Event,
    FlowBoundary,
    HoldingValue,
    Instrument,
    Ledger,
    Mark,
    Portfolio,
    TraceOperand,
    Translation,
    Valuation,
    exact_twr,
    replay,
)
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.engine.trace_adapters import portfolio_trace
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import market_repo, portfolio_repo, trace_repo

MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_IMPORT_ROWS = 1000


def price_mark(conn: sqlite3.Connection, p: Portfolio, inst: Instrument, as_of: str) -> Mark:
    series = [
        s
        for s in market_repo.list_series(conn, security_id=inst.security_id)
        if s.kind == "price"
        and s.currency == inst.currency
        and s.denomination == inst.regime
        and s.basis == "unadjusted"
        and (inst.price_series_id is None or s.id == inst.price_series_id)
    ]
    if len(series) != 1:
        return Mark(
            inst.security_id,
            "",
            None,
            inst.key,
            reason="Missing or ambiguous compatible unadjusted price series",
        )
    rows = market_repo.observations(conn, series[0].id, as_of=as_of)
    if not rows:
        return Mark(inst.security_id, "", None, inst.key, reason="No released price observation")
    obs = rows[-1]
    age = age_days(obs, as_of)
    if not usable(obs, as_of):
        status, reason = MetricStatus.NA, "Unverified or missing price"
    elif age > p.max_age:
        status, reason = MetricStatus.STALE, f"Stale price ({age} days)"
    elif obs.observed != as_of:
        status, reason = MetricStatus.QUALIFIED, "Historical mark, not aligned to valuation date"
    elif obs.value is None or obs.value <= 0:
        status, reason = MetricStatus.NA, "Nonpositive price"
    else:
        status, reason = MetricStatus.READY, "Dated observation, not executable quote"
    return Mark(
        inst.security_id, obs.observed, obs.value, inst.key, obs.id, obs.source, status, reason
    )


def translate(
    conn: sqlite3.Connection, p: Portfolio, amount: Decimal, currency: CurrencyKey, day: str
) -> Translation:
    if currency == p.base:
        return Translation(amount, (), "Same explicit currency/regime")
    if amount == 0:
        return Translation(ZERO, (), "Zero exposure; no rate required")
    if currency[0] == p.base_currency:
        return Translation(None, (), "Denomination mismatch; no implicit redenomination")
    defs = [
        s
        for s in market_repo.list_series(conn, macro_only=True)
        if s.kind == "fx"
        and s.purpose == p.fx_purpose
        and {(s.quote_base, s.quote_base_regime), (s.quote_counter, s.quote_counter_regime)}
        == {currency, p.base}
    ]
    if len(defs) != 1:
        return Translation(None, (), "Missing or ambiguous purpose-specific FX series")
    rows = market_repo.observations(conn, defs[0].id, as_of=day)
    obs = next((r for r in rows if r.observed == day), None)
    if obs is None:
        return Translation(None, (), "No exact-date released FX observation")
    result = convert_fx(
        amount,
        defs[0],
        obs,
        from_currency=currency[0],
        to_currency=p.base_currency,
        from_regime=currency[1],
        to_regime=p.base_regime,
        purpose=p.fx_purpose,
        as_of=day,
        max_age=0,
    )
    return Translation(
        result.value,
        result.inputs,
        f"{result.formula} | {obs.source} | observed {obs.observed}, released {obs.released}; {result.reason}",
    )


def build_valuation(conn: sqlite3.Connection, p: Portfolio, as_of: str) -> tuple[Ledger, Valuation]:
    iso_day(as_of)
    inst = portfolio_repo.instruments(conn, p.id)
    ledger = replay(p, inst, portfolio_repo.events(conn, p.id, as_of), as_of=as_of)
    defs = {i.security_id: i for i in inst}
    issues = list(ledger.issues)
    nav_ops: list[TraceOperand] = []
    flow_ops: list[TraceOperand] = []
    holdings = []
    covered = ZERO
    cash_base = ZERO
    cash_ok = True
    with localcontext() as ctx:
        ctx.prec = PRECISION
        for key, amount in sorted(ledger.cash.items()):
            converted = translate(conn, p, amount, key, as_of)
            nav_ops.append(
                TraceOperand(
                    f"cash {key[0]} ({key[1]})",
                    converted.amount,
                    p.base_currency,
                    tuple(ledger.active_ids) + converted.source_ids,
                    as_of,
                    f"{amount} {key[0]} | {converted.note}",
                )
            )
            if converted.amount is None:
                cash_ok = False
                issues.append(f"{key[0]} cash: {converted.note}")
            else:
                cash_base += converted.amount
                covered += converted.amount
        for sid, h in sorted(ledger.holdings.items()):
            if h.quantity <= 0:
                continue
            mark = price_mark(conn, p, defs[sid], as_of)
            if mark.status is not MetricStatus.READY or mark.price is None:
                issues.append(f"{sid}: {mark.reason}")
                mv = None
                t = Translation(None, (), "Price not eligible")
            else:
                mv = h.quantity * mark.price
                t = translate(conn, p, mv, h.currency, as_of)
                if t.amount is None:
                    issues.append(f"{sid}: {t.note}")
            lineage = (
                h.event_ids + ((mark.observation_id,) if mark.observation_id else ()) + t.source_ids
            )
            nav_ops.append(
                TraceOperand(
                    f"holding {sid}",
                    t.amount,
                    p.base_currency,
                    lineage,
                    as_of,
                    f"{h.quantity} × {mark.price if mark.price is not None else 'N/A'} {h.currency[0]} | {mark.date} | {mark.source} | {t.note}",
                )
            )
            if t.amount is not None:
                covered += t.amount
            holdings.append(
                HoldingValue(h, mark, mv, t.amount, mv - h.basis if mv is not None else None, t)
            )
        nav = CalculationTrace(
            "PF.NAV",
            "Σ translated cash + Σ verified dated holding values",
            " + ".join(str(o.value) if o.value is not None else "N/A" for o in nav_ops)
            or "No posted balances",
            covered if not issues else None,
            p.base_currency,
            MetricStatus.READY if not issues else MetricStatus.QUALIFIED,
            as_of,
            tuple(nav_ops),
            tuple(issues),
        )
        flow_total = ZERO
        flow_issues = list(ledger.issues)
        for f in ledger.flows:
            t = translate(conn, p, f.amount, f.currency, f.date)
            flow_ops.append(
                TraceOperand(
                    f"external flow {f.event_id}",
                    t.amount,
                    p.base_currency,
                    (f.event_id, *t.source_ids),
                    f.date,
                    f"{f.amount} {f.currency[0]} | {t.note}",
                )
            )
            if t.amount is None:
                flow_issues.append(f"{f.event_id}: {t.note}")
            else:
                flow_total += t.amount
        flows = CalculationTrace(
            "PF.FLOWS",
            "Σ dated translated external cash contributions",
            " + ".join(str(o.value) if o.value is not None else "N/A" for o in flow_ops) or "0",
            flow_total if not flow_issues else None,
            p.base_currency,
            MetricStatus.READY if not flow_issues else MetricStatus.QUALIFIED,
            as_of,
            tuple(flow_ops),
            tuple(flow_issues),
        )
        pnl_value = (
            nav.value - flows.value if nav.value is not None and flows.value is not None else None
        )
        pnl = CalculationTrace(
            "PF.PNL",
            "complete NAV − net external contributions",
            f"{nav.value} − {flows.value}" if pnl_value is not None else "N/A",
            pnl_value,
            p.base_currency,
            MetricStatus.READY if pnl_value is not None else MetricStatus.QUALIFIED,
            as_of,
            (
                TraceOperand("NAV", nav.value, p.base_currency, nav.input_ids, as_of),
                TraceOperand(
                    "net external contributions",
                    flows.value,
                    p.base_currency,
                    flows.input_ids,
                    as_of,
                ),
            ),
            tuple(issues + flow_issues),
        )
    return ledger, Valuation(
        as_of,
        tuple(holdings),
        covered,
        nav,
        flows,
        pnl,
        cash_base if cash_ok else None,
        tuple(issues),
    )


def performance(conn: sqlite3.Connection, p: Portfolio, start: str, end: str) -> CalculationTrace:
    if iso_day(start) >= iso_day(end):
        raise ValueError("Performance start must precede end")
    _, initial = build_valuation(conn, p, start)
    final_ledger, final = build_valuation(conn, p, end)
    saved = portfolio_repo.boundaries(conn, p.id)
    flows = []
    for f in final_ledger.flows:
        if not start < f.date <= end:
            continue
        t = translate(conn, p, f.amount, f.currency, f.date)
        b = saved.get(f.event_id)
        # Exact pre/post external-flow values are an explicit verified source, never inferred
        # from daily closing marks (flow may have occurred earlier during the session).
        flows.append(
            FlowBoundary(
                f.event_id,
                f.date,
                f.sequence,
                t.amount,
                decimal_value(b.before_text) if b else None,
                decimal_value(b.after_text) if b else None,
                (b.id, *t.source_ids) if b else t.source_ids,
                b.source if b else "",
            )
        )
    # Any later reversal of an event on/before the starting valuation changes the
    # historical baseline. Recalculate both from same knowledge set or refuse exact TWR.
    all_events = portfolio_repo.events(conn, p.id, end)
    reversed_prior = {
        e.reversal_of
        for e in all_events
        if e.kind == "reverse" and e.state == "Verified" and start < e.effective <= end
    }
    corrections = [e.id for e in all_events if e.id in reversed_prior and e.effective <= start]
    reasons = list(initial.issues) + list(final.issues)
    if corrections:
        reasons.append("Historical reversal overlaps starting NAV; restate period explicitly")
    return exact_twr(
        initial.nav.value,
        final.nav.value,
        flows,
        as_of=end,
        initial_ids=initial.nav.input_ids,
        end_ids=final.nav.input_ids,
        extra_issues=tuple(reasons),
    )


def benchmark_return(
    conn: sqlite3.Connection, p: Portfolio, series_id: str, start: str, end: str
) -> CalculationTrace:
    s = market_repo.get_series(conn, series_id)
    formula = "end total-return index / start total-return index − 1"
    if (
        s.kind != "benchmark"
        or s.basis != "total-return"
        or s.currency != p.base_currency
        or s.denomination != p.base_regime
    ):
        return CalculationTrace(
            "PF.BENCHMARK",
            formula,
            "N/A",
            None,
            "fraction",
            MetricStatus.NA,
            end,
            warnings=("Benchmark must explicitly be total-return and match base currency/regime",),
        )
    rows = {r.observed: r for r in market_repo.observations(conn, s.id, as_of=end)}
    a, b = rows.get(start), rows.get(end)
    if (
        not usable(a, start)
        or not usable(b, end)
        or a is None
        or b is None
        or a.value is None
        or b.value is None
        or a.value <= 0
        or b.value <= 0
    ):
        return CalculationTrace(
            "PF.BENCHMARK",
            formula,
            "N/A",
            None,
            "fraction",
            MetricStatus.NA,
            end,
            warnings=("Exact dated verified index observations required",),
        )
    with localcontext() as ctx:
        ctx.prec = PRECISION
        value = b.value / a.value - 1
    return CalculationTrace(
        "PF.BENCHMARK",
        formula,
        f"{b.value}/{a.value} − 1",
        value,
        "fraction",
        MetricStatus.READY,
        end,
        (
            TraceOperand("start index", a.value, s.unit, (a.id,), start, a.source),
            TraceOperand("end index", b.value, s.unit, (b.id,), end, b.source),
        ),
    )


@dataclass(frozen=True)
class Reconciled:
    record: portfolio_repo.Reconciliation
    actual: Decimal
    difference: Decimal
    matched: bool


def reconcile(conn: sqlite3.Connection, p: Portfolio) -> list[Reconciled]:
    out = []
    instruments = portfolio_repo.instruments(conn, p.id)
    for r in portfolio_repo.reconciliations(conn, p.id):
        ledger = replay(
            p, instruments, portfolio_repo.events(conn, p.id, r.effective), as_of=r.effective
        )
        if r.kind == "cash":
            actual = ledger.cash.get((r.key, r.regime), ZERO)
        else:
            h = ledger.holdings.get(r.key)
            actual = h.quantity if h is not None else ZERO
        diff = actual - decimal_value(r.expected_text)
        out.append(Reconciled(r, actual, diff, diff == 0 and not ledger.issues))
    return out


@dataclass(frozen=True)
class StagedEvents:
    events: tuple[Event, ...]
    errors: tuple[str, ...]


EVENT_HEADERS = tuple(f.name for f in fields(Event) if f.name != "portfolio_id")


def safe_text(v: str) -> str:
    return (
        "'" + v
        if v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n"))
        or v.startswith(("\t", "\r", "\n"))
        else v
    )


def stage_csv(path: Path, p: Portfolio) -> StagedEvents:
    out = []
    try:
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".csv":
            raise ValueError("Select plain CSV (no symlinks)")
        with path.open("rb") as stream:
            raw = stream.read(MAX_IMPORT_BYTES + 1)
        if len(raw) > MAX_IMPORT_BYTES:
            raise ValueError("CSV byte limit exceeded")
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        if reader.fieldnames is None or tuple(reader.fieldnames) != EVENT_HEADERS:
            raise ValueError("Use exact event CSV headers from the provided template")
        seen = set()
        for index, row in enumerate(reader, 2):
            if index > MAX_IMPORT_ROWS + 1 or None in row or any(v is None for v in row.values()):
                raise ValueError("Malformed or oversized CSV")
            values: dict[str, Any] = dict(row)
            values["sequence"] = int(values["sequence"])
            for name in (
                "security_id",
                "quantity_text",
                "price_text",
                "amount_text",
                "target_amount_text",
                "reversal_of",
            ):
                values[name] = values[name] or None
            event = Event(portfolio_id=p.id, **values)
            event.structural_validate()
            if event.id in seen:
                raise ValueError(f"Duplicate ID within batch: {event.id}")
            seen.add(event.id)
            out.append(event)
    except (OSError, ValueError, TypeError, UnicodeError, csv.Error) as exc:
        return StagedEvents((), (str(exc) or "Invalid CSV",))
    return StagedEvents(tuple(sorted(out, key=lambda e: e.order)), ())


def commit_batch(conn: sqlite3.Connection, stage: StagedEvents, *, today: str) -> int:
    if stage.errors or not stage.events:
        raise ValueError("No valid staged events")
    with transaction(conn):
        for e in stage.events:
            portfolio_repo.post_event(conn, e, today=today)
    return len(stage.events)


def export_events(path: Path, events: list[Event]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(EVENT_HEADERS)
        for e in events:
            writer.writerow(
                safe_text(v)
                if isinstance(v, str)
                and k
                not in (
                    "quantity_text",
                    "price_text",
                    "amount_text",
                    "fee_text",
                    "target_amount_text",
                )
                else v
                for k, v in ((k, getattr(e, k)) for k in EVENT_HEADERS)
            )


def _trace_data(t: CalculationTrace) -> dict[str, object]:
    d = asdict(t)
    d["trace_id"] = t.trace_id
    return d


def freeze_report(
    conn: sqlite3.Connection, p: Portfolio, start: str, end: str, benchmark_id: str = ""
) -> portfolio_repo.Snapshot:
    ledger, val = build_valuation(conn, p, end)
    twr = performance(conn, p, start, end)
    bench = benchmark_return(conn, p, benchmark_id, start, end) if benchmark_id else None
    history_ids: set[str] = set()
    history, dd = nav_history(conn, p, start, end, lineage=history_ids)
    report_events = portfolio_repo.events(conn, p.id, end)
    report_event_ids = {e.id for e in report_events}
    monthly = monthly_returns(conn, p, start, end, lineage=history_ids)
    allocation = exposures(conn, p, val, ledger)
    data: dict[str, object] = {
        "portfolio": asdict(p),
        "model_version": VERSION,
        "start": start,
        "end": end,
        "as_of": end,
        "cash": [
            {"currency": k[0], "regime": k[1], "balance": v} for k, v in sorted(ledger.cash.items())
        ],
        "holdings": [
            {
                "holding": asdict(h.holding),
                "mark": asdict(h.mark),
                "local_value": h.market_value,
                "base_value": h.base_value,
                "unrealized": h.unrealized,
                "translation": asdict(h.translation),
            }
            for h in val.holdings
        ],
        "sampled_nav": history,
        "monthly_returns": monthly,
        "allocation": [asdict(x) for x in allocation],
        "traces": [
            _trace_data(x)
            for x in (
                val.nav,
                val.external_flows,
                val.pnl,
                twr,
                dd,
                *ledger.traces,
                *([bench] if bench else []),
            )
        ],
        "events": [asdict(e) for e in report_events],
        "instruments": [asdict(i) for i in portfolio_repo.instruments(conn, p.id)],
        "reconciliation": [asdict(r) for r in reconcile(conn, p) if r.record.effective <= end],
        "flow_boundaries": [
            asdict(b)
            for b in portfolio_repo.boundaries(conn, p.id).values()
            if b.event_id in report_event_ids
        ],
        "issues": list(val.issues),
        "covered_amount": val.covered_amount,
        "note": "Dated observations, not executable prices. Historical/educational returns, not forecasts.",
    }
    # Preserve full referenced observations, including FX and benchmark source text.
    ids = {
        i
        for t in (
            val.nav,
            val.external_flows,
            val.pnl,
            twr,
            *ledger.traces,
            *([bench] if bench else []),
        )
        for i in t.input_ids
    }
    records = []
    for i in sorted(ids | history_ids):
        row = conn.execute("SELECT * FROM research_observation WHERE id=?", (i,)).fetchone()
        if row is not None:
            records.append(
                {
                    "observation": dict(row),
                    "series": asdict(market_repo.get_series(conn, row["series_id"])),
                }
            )
    data["observation_lineage"] = records
    traces = tuple(
        portfolio_trace(t)
        for t in (
            val.nav,
            val.external_flows,
            val.pnl,
            twr,
            dd,
            *ledger.traces,
            *([bench] if bench else []),
        )
    )
    data["formula_trace_digests"] = sorted({trace_repo.archive(conn, t) for t in traces})
    saved = portfolio_repo.save_snapshot(conn, p.id, end, data)
    for t in traces:
        trace_repo.link(conn, "portfolio", saved.id, t)
    return saved


def write_snapshot_json(path: Path, snapshot: portfolio_repo.Snapshot) -> None:
    if hashlib.sha256(snapshot.body_json.encode()).hexdigest() != snapshot.sha256:
        raise ValueError("Snapshot hash mismatch")
    path.write_text(snapshot.body_json, encoding="utf-8")


def write_snapshot_csv(path: Path, snapshot: portfolio_repo.Snapshot) -> None:
    if hashlib.sha256(snapshot.body_json.encode()).hexdigest() != snapshot.sha256:
        raise ValueError("Snapshot hash mismatch")
    data = json.loads(snapshot.body_json)
    with path.open("w", encoding="utf-8", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(
            [
                "snapshot_id",
                "sha256",
                "workspace",
                "as_of",
                "metric",
                "value",
                "unit",
                "status",
                "formula",
                "substitution",
                "trace_id",
                "warnings",
            ]
        )
        for t in data["traces"]:
            w.writerow(
                [
                    snapshot.id,
                    snapshot.sha256,
                    data["portfolio"]["workspace_kind"],
                    snapshot.as_of,
                    t["metric"],
                    t["value"],
                    safe_text(t["unit"]),
                    t["status"],
                    safe_text(t["formula"]),
                    safe_text(t["substitution"]),
                    t["trace_id"],
                    safe_text("; ".join(t["warnings"])),
                ]
            )


@dataclass(frozen=True)
class Exposure:
    dimension: str
    label: str
    value: Decimal
    share: Decimal


def exposures(
    conn: sqlite3.Connection, p: Portfolio, val: Valuation, ledger: Ledger
) -> list[Exposure]:
    """Full-denominator allocation only; no false percentages for qualified NAV."""
    from vanguard.infrastructure.repositories import companies_repo

    if val.nav.value is None or val.nav.value <= 0:
        return []
    definitions = {i.security_id: i for i in portfolio_repo.instruments(conn, p.id)}
    totals: dict[tuple[str, str], Decimal] = {}

    def add(dimension: str, label: str, value: Decimal) -> None:
        key = (dimension, label)
        totals[key] = totals.get(key, ZERO) + value

    with localcontext() as ctx:
        ctx.prec = PRECISION
        for h in val.holdings:
            assert h.base_value is not None
            sec = companies_repo.get_security(conn, h.holding.security_id)
            issuer = companies_repo.get_issuer(conn, sec.issuer_id)
            inst = definitions[sec.id]
            add("Issuer", issuer.legal_name_en, h.base_value)
            add("Sector", issuer.sector or "Unspecified", h.base_value)
            add("Asset class", inst.asset_type, h.base_value)
            add("Currency", f"{inst.currency} / {inst.regime}", h.base_value)
        for key, amount in ledger.cash.items():
            t = translate(conn, p, amount, key, val.as_of)
            if t.amount is not None:
                for dimension in ("Issuer", "Sector", "Asset class"):
                    add(dimension, "Cash", t.amount)
                add("Currency", f"{key[0]} / {key[1]}", t.amount)
        return [Exposure(d, k, v, v / val.nav.value) for (d, k), v in sorted(totals.items())]


def nav_history(
    conn: sqlite3.Connection,
    p: Portfolio,
    start: str,
    end: str,
    *,
    max_points: int = 40,
    lineage: set[str] | None = None,
) -> tuple[list[tuple[str, Decimal | None]], CalculationTrace]:
    """Observe ledger and quote dates only; don't fill absent daily data."""
    from vanguard.domain.engine.portfolio import drawdown

    if iso_day(start) > iso_day(end):
        raise ValueError("Invalid history range")
    candidates = {start, end}
    for inst in portfolio_repo.instruments(conn, p.id):
        for s in market_repo.list_series(conn, security_id=inst.security_id):
            if s.kind == "price":
                candidates.update(
                    r.observed
                    for r in market_repo.observations(conn, s.id, as_of=end)
                    if start <= r.observed <= end
                )
    rows = portfolio_repo.events(conn, p.id, end)
    candidates.update(e.effective for e in rows if start <= e.effective <= end)
    dates = sorted(candidates)
    truncated = len(dates) > max_points
    if truncated:
        dates = [dates[0], *dates[-(max_points - 1) :]]
    points = []
    for day in dates:
        _, val = build_valuation(conn, p, day)
        points.append((day, val.nav.value))
        if lineage is not None:
            lineage.update(val.nav.input_ids)
    ledger, _ = build_valuation(conn, p, end)
    if any(start < f.date <= end for f in ledger.flows):
        dd = CalculationTrace(
            "PF.DRAWDOWN",
            "min(NAV / prior peak − 1)",
            "N/A",
            None,
            "fraction",
            MetricStatus.NA,
            end,
            warnings=("External flows in interval: exact return-index drawdown unavailable",),
        )
    else:
        dd = drawdown(points, as_of=end)
    if truncated:
        from dataclasses import replace

        dd = replace(
            dd, warnings=dd.warnings + ("Sample capped at first and most recent 39 dated points",)
        )
    return points, dd


def monthly_returns(
    conn: sqlite3.Connection, p: Portfolio, start: str, end: str, *, lineage: set[str] | None = None
) -> list[tuple[str, Decimal | None]]:
    """Only complete calendar month endpoints, with exact flow valuations or N/A."""
    import calendar
    from datetime import date

    first, last = iso_day(start), iso_day(end)
    year, month = first.year, first.month
    rows = []
    for _ in range(60):
        day = date(year, month, calendar.monthrange(year, month)[1])
        if day > last:
            break
        prev_month = month - 1 if month > 1 else 12
        prev_year = year if month > 1 else year - 1
        previous = date(prev_year, prev_month, calendar.monthrange(prev_year, prev_month)[1])
        if previous >= first:
            trace = performance(conn, p, previous.isoformat(), day.isoformat())
            rows.append((f"{year:04d}-{month:02d}", trace.value))
            if lineage is not None:
                lineage.update(trace.input_ids)
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
    return rows
