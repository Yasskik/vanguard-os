"""Research use cases: safe staging, authoritative screens, and traceable exports."""

from __future__ import annotations

import csv
import hashlib
import io
import sqlite3
import zipfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from vanguard.domain.engine.market import (
    Observation,
    ResearchValue,
    Series,
    age_days,
    iso_day,
    price_metric,
    sample_summary,
    usable,
)
from vanguard.domain.engine.metrics import compute_all_metrics
from vanguard.domain.engine.periods import PeriodBundle
from vanguard.domain.engine.results import MetricStatus
from vanguard.domain.facts import RevisionStatus
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import (
    companies_repo,
    data_desk_repo,
    forecast_repo,
    market_repo,
)


def _safe_text_cell(value: str) -> str:
    return (
        "'" + value
        if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))
        else value
    )


MAX_BYTES = 20 * 1024**2
MAX_ROWS = 10000
HEADERS = ("observed", "released", "value", "scale", "source", "verified", "reason")


@dataclass(frozen=True)
class StagedRows:
    items: tuple[Observation, ...]
    errors: tuple[str, ...]


def stage_file(path: Path, series: Series, *, as_of: str) -> StagedRows:
    """Import one explicitly selected series with a confirmation boundary."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return StagedRows((), ("Missing, oversized or symlinked input",))
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return StagedRows((), ("Oversized input",))
    except OSError:
        return StagedRows((), ("Unable to read input file",))
    digest = hashlib.sha256(raw).hexdigest()
    items: list[Observation] = []
    errors: list[str] = []
    seen: set[str] = set()

    def parse(headers: list[str], rows: Any) -> None:
        if len(set(headers)) != len(headers) or not set(HEADERS[:6]).issubset(headers):
            raise ValueError("Required unique headers: " + ", ".join(HEADERS[:6]))
        for index, row in enumerate(rows, 2):
            if index > MAX_ROWS + 1:
                raise ValueError("Row limit exceeded")
            if len(row) != len(headers):
                errors.append(f"Row {index}: malformed columns")
                continue
            fields = dict(zip(headers, row, strict=True))
            try:
                if fields["verified"].lower() not in ("yes", "no"):
                    raise ValueError("verified must be yes/no")
                obs = Observation(
                    "",
                    series.id,
                    fields["observed"],
                    fields["released"],
                    fields["value"] or None,
                    int(fields["scale"]),
                    fields["source"] + f" | import SHA256={digest} row {index}"
                    if fields["source"].strip()
                    else "",
                    fields["verified"].lower() == "yes",
                    reason=fields.get("reason", ""),
                )
                obs.validate(series, as_of)
                if obs.observed in seen:
                    raise ValueError("Duplicate date in batch")
                seen.add(obs.observed)
                items.append(obs)
            except (ValueError, ArithmeticError) as exc:
                errors.append(f"Row {index}: {exc}")

    try:
        if path.suffix.lower() == ".csv":
            with io.StringIO(raw.decode("utf-8-sig"), newline="") as csv_stream:
                reader = csv.reader(csv_stream)
                parse([x.strip() for x in next(reader)], reader)
        elif path.suffix.lower() == ".xlsx":
            import openpyxl

            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                files = archive.infolist()
                if (
                    len(files) > 2000
                    or sum(f.file_size for f in files) > MAX_BYTES * 4
                    or any(
                        "vbaproject" in f.filename.lower()
                        or f.filename.lower().endswith(".bin")
                        or "externallinks" in f.filename.lower()
                        for f in files
                    )
                ):
                    raise ValueError("Workbook contains unsafe or oversized content")
            wb = openpyxl.load_workbook(
                io.BytesIO(raw), read_only=True, data_only=False, keep_links=False
            )
            try:
                sheet = wb.active
                if sheet is None or sheet.max_column is None or sheet.max_column > 32:
                    raise ValueError("Invalid or oversized sheet")

                def values() -> Any:
                    for row in sheet.iter_rows():
                        if any(
                            getattr(c, "data_type", None) == "f" or isinstance(c.value, float)
                            for c in row
                        ):
                            raise ValueError(
                                "Formula and floating-point cells rejected; enter exact decimal text"
                            )
                        yield ["" if c.value is None else str(c.value).strip() for c in row]

                rows = values()
                parse(next(rows), rows)
            finally:
                wb.close()
        else:
            raise ValueError("Only CSV and XLSX supported")
    except Exception as exc:  # noqa: BLE001 - malformed spreadsheet parser boundary, fail closed
        errors.append(
            f"Input rejected: {type(exc).__name__}: {str(exc)[:240]}"
            if str(exc)
            else "Empty or invalid input"
        )
    return StagedRows(tuple(items), tuple(errors))


def commit_stage(conn: sqlite3.Connection, stage: StagedRows, *, as_of: str) -> int:
    if stage.errors or not stage.items:
        raise ValueError("Invalid or empty staged batch")
    with transaction(conn):
        for obs in stage.items:
            market_repo.record_observation(conn, obs, as_of=as_of)
    return len(stage.items)


@dataclass(frozen=True)
class ScreenRow:
    security_id: str
    name: str
    ticker: str
    sector: str
    model: str
    market: str
    currency: str
    denomination: str
    price_date: str
    period_end: str
    age: int | None
    price: Decimal | None
    volume: Decimal | None
    values: dict[str, ResearchValue]
    status: str
    reason: str
    basis: str = ""
    price_definition: str = ""
    share_class: str = ""


@dataclass(frozen=True)
class Screen:
    as_of: str
    period_end: str
    rows: tuple[ScreenRow, ...]
    metric: str
    eligible_ids: tuple[str, ...]
    excluded: dict[str, str]
    median: Decimal | None
    percentiles: dict[str, Decimal]


def _pick(
    conn: sqlite3.Connection, series: list[Series], kind: str, as_of: str, *, exact_date: str = ""
) -> tuple[Series, Observation] | None:
    candidates = []
    for definition in series:
        if definition.kind != kind:
            continue
        records = market_repo.observations(conn, definition.id, as_of=as_of)
        if exact_date:
            records = [r for r in records if r.observed == exact_date]
        if records:
            candidates.append((definition, records[-1]))
    # No hidden selection from multiple price types, sessions or sources.
    return candidates[0] if len(candidates) == 1 else None


def _financial_metrics(
    conn: sqlite3.Connection, issuer_id: str, period_end: str, as_of: str, model: str
) -> dict[str, ResearchValue]:
    """Strictly select released Ready annual consolidated as-reported facts; no future information."""
    sources = {s.id: s for s in data_desk_repo.list_source_documents(conn, issuer_id=issuer_id)}
    bundles = []
    for period in data_desk_repo.list_periods(conn, issuer_id):
        if (
            period.period_end > period_end
            or period.period_type != "annual"
            or period.scope != "consolidated"
            or period.basis != "as-reported"
        ):
            continue
        revs = data_desk_repo.list_revisions(conn, issuer_id, period_id=period.id)
        # Current accepted revision only; never silently roll back to previously superseded data.
        active = [r for r in revs if r.status != RevisionStatus.SUPERSEDED]
        if len(active) != 1 or active[0].status != RevisionStatus.READY:
            continue
        rev = active[0]
        facts = data_desk_repo.list_facts(conn, rev.id)
        # Release metadata must exist for all numeric operands; synthetic fixture can be incomplete.
        if not facts or any(
            f.value_text is not None
            and (
                f.source_id not in sources
                or not sources[f.source_id].publication_date
                or (sources[f.source_id].publication_date or "") > as_of
                or f.value_state.value != "Verified"
            )
            for f in facts
        ):
            continue
        bundles.append(PeriodBundle(period, rev, tuple(facts)))
    bundles.sort(key=lambda b: b.period.period_end)
    matching = [b for b in bundles if b.period.period_end == period_end]
    if len(matching) != 1:
        return {}
    current = matching[0]
    prior_candidates = [b for b in bundles if b.period.period_end < period_end]
    prior = prior_candidates[-1] if prior_candidates else None
    if prior and (
        iso_day(current.period.period_end) - iso_day(prior.period.period_end)
    ).days not in range(364, 367):
        prior = None
    if model == "corporate":
        return {
            r.metric_id: ResearchValue(
                r.metric_id,
                r.value,
                r.unit,
                r.status,
                r.formula_text,
                tuple(op.fact_id or "" for op in r.operands),
                "; ".join(r.warnings),
                r.formula_version,
            )
            for r in compute_all_metrics(current, prior)
            if r.metric_id in ("FS.ROE", "FS.NET_MARGIN", "FS.GROSS_MARGIN")
        }
    if model == "bank":
        numeric_facts = [f for f in current.facts if f.value_text is not None]
        if len({f.currency for f in numeric_facts if f.currency}) != 1 or len(
            {f.account_id for f in numeric_facts}
        ) != len(numeric_facts):
            return {}
        from vanguard.domain.engine.banking import BankFact, compute_bank_kpi_set

        fact_map = {
            f.account_id: BankFact(
                account_id=f.account_id or "",
                value=Decimal(f.value_text) * f.scale if f.value_text is not None else None,
                currency=f.currency,
                period_start=current.period.period_start,
                period_end=period_end,
                raw_label=f.raw_label,
                source_note=f.source_locator,
                fact_id=f.id,
                scale=1,
            )
            for f in current.facts
            if f.account_id
        }
        out = {}
        for k, v in compute_bank_kpi_set(fact_map).items():
            if k in ("BANK.NPL", "BANK.Coverage", "BANK.COVERAGE", "BANK.NIM", "BANK.CAR"):
                # Store complete fact set IDs (not just a display value).
                out[k] = ResearchValue(
                    k,
                    v.value,
                    "fraction",
                    v.status,
                    v.formula_text,
                    tuple(f.id for f in current.facts),
                    "Bank-specific",
                    "1.2.0",
                )
        return out
    return {}


def build_screen(
    conn: sqlite3.Connection,
    *,
    as_of: str,
    period_end: str,
    max_age: int = 7,
    sector: str = "",
    model: str = "",
    market: str = "",
    currency: str = "",
    watched: bool = False,
    metric: str = "MARKET.PE",
) -> Screen:
    if iso_day(period_end) > iso_day(as_of) or not 0 <= max_age <= 365:
        raise ValueError("Invalid period or price freshness threshold")
    rows = []
    for issuer in companies_repo.list_issuers(conn):
        if (
            issuer.is_archived
            or (sector and issuer.sector != sector)
            or (model and issuer.model_type != model)
            or (watched and not companies_repo.is_watchlisted(conn, issuer.id))
        ):
            continue
        fundamentals = _financial_metrics(conn, issuer.id, period_end, as_of, issuer.model_type)
        for sec in companies_repo.list_securities(conn, issuer.id):
            if sec.archived_at is not None:
                continue
            definitions = [
                s
                for s in market_repo.list_series(conn, security_id=sec.id)
                if not market or s.market == market
            ]
            marks = [s for s in definitions if not currency or s.currency == currency]
            selected = _pick(conn, marks, "price", as_of)
            labels = [
                i.ticker
                for i in companies_repo.list_identifiers(conn, sec.id)
                if i.effective_from <= as_of and (i.effective_to is None or i.effective_to >= as_of)
            ]
            ticker = "/".join(labels)
            values = dict(fundamentals)
            if selected is None:
                rows.append(
                    ScreenRow(
                        sec.id,
                        issuer.legal_name_en,
                        ticker,
                        issuer.sector,
                        issuer.model_type,
                        "",
                        "",
                        "",
                        "",
                        period_end,
                        None,
                        None,
                        None,
                        values,
                        "N/A",
                        "No unique matching price series/observation",
                    )
                )
                continue
            series, obs = selected
            age = age_days(obs, as_of)
            ok = usable(obs, as_of) and age <= max_age
            price = obs.value if obs.verified else None
            reason = "" if ok else "Stale price" if age > max_age else "Price missing/unverified"
            inputs = [
                s for s in definitions if s.market == series.market and s.basis == series.basis
            ]
            for kind in ("shares", "eps", "bvps", "dps"):
                pair = _pick(
                    conn,
                    inputs,
                    kind,
                    as_of,
                    exact_date=obs.observed if kind == "shares" else period_end,
                )
                if pair:
                    val = price_metric(kind, series, obs, *pair, as_of=as_of, max_age=max_age)
                    values[val.metric] = val
            volume_pair = _pick(conn, inputs, "volume", as_of, exact_date=obs.observed)
            volume = volume_pair[1].value if volume_pair and usable(volume_pair[1], as_of) else None
            if volume is None or volume == 0:
                reason = (reason + "; " if reason else "") + (
                    "Volume unavailable" if volume is None else "Zero reported volume"
                )
            values["MARKET.PRICE"] = ResearchValue(
                "MARKET.PRICE",
                price,
                series.unit,
                MetricStatus.READY
                if ok
                else MetricStatus.STALE
                if age > max_age
                else MetricStatus.NA,
                "Observed price (not executable)",
                (obs.id,),
                reason,
            )
            rows.append(
                ScreenRow(
                    sec.id,
                    issuer.legal_name_en,
                    ticker,
                    issuer.sector,
                    issuer.model_type,
                    series.market,
                    series.currency,
                    series.denomination,
                    obs.observed,
                    period_end,
                    age,
                    price,
                    volume,
                    values,
                    "Ready" if ok else "Stale / unavailable",
                    reason,
                    series.basis,
                    series.definition,
                    sec.share_class,
                )
            )
    # Peer group must share industry/sector, market, currency, denomination and price date.
    rows.sort(key=lambda r: (r.name, r.security_id))
    eligible = []
    excluded = {}
    groups = {
        (
            r.model,
            r.sector,
            r.market,
            r.currency,
            r.denomination,
            r.price_date,
            r.basis,
            r.price_definition,
            r.share_class,
        )
        for r in rows
        if r.status == "Ready"
        and metric in r.values
        and r.values[metric].status == MetricStatus.READY
        and r.values[metric].value is not None
    }
    for r in rows:
        v = r.values.get(metric)
        if r.status != "Ready" or v is None or v.status != MetricStatus.READY or v.value is None:
            excluded[r.security_id] = r.reason or (v.reason if v else "Metric unavailable")
        elif len(groups) != 1:
            excluded[r.security_id] = (
                "Mixed peer groups: filter comparable model, sector, market, currency, date and price basis"
            )
        else:
            eligible.append(r)
    vals = [r.values[metric].value for r in eligible]
    numeric = [v for v in vals if v is not None]
    _, med, ranks = sample_summary(numeric)
    return Screen(
        as_of,
        period_end,
        tuple(rows),
        metric,
        tuple(r.security_id for r in eligible),
        excluded,
        med,
        dict(zip((r.security_id for r in eligible), ranks, strict=False)),
    )


def export_screen(path: Path, screen: Screen) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "as_of",
                "period_end",
                "security_id",
                "issuer",
                "ticker",
                "sector",
                "model",
                "market",
                "currency",
                "regime",
                "price_date",
                "age_days",
                "metric",
                "value",
                "unit",
                "status",
                "formula",
                "input_ids",
                "version",
                "exclusion",
                "sample_n",
                "median",
                "percentile",
            ]
        )
        for row in screen.rows:
            for mid, val in sorted(
                (
                    row.values
                    or {
                        "MARKET.PRICE": ResearchValue(
                            "MARKET.PRICE", None, "", MetricStatus.NA, "", reason=row.reason
                        )
                    }
                ).items()
            ):
                writer.writerow(
                    [
                        screen.as_of,
                        screen.period_end,
                        row.security_id,
                        _safe_text_cell(row.name),
                        _safe_text_cell(row.ticker),
                        _safe_text_cell(row.sector),
                        row.model,
                        _safe_text_cell(row.market),
                        _safe_text_cell(row.currency),
                        _safe_text_cell(row.denomination),
                        row.price_date,
                        row.age,
                        mid,
                        val.value,
                        _safe_text_cell(val.unit),
                        val.status.value,
                        _safe_text_cell(val.formula),
                        _safe_text_cell("|".join(val.inputs)),
                        val.version,
                        _safe_text_cell(screen.excluded.get(row.security_id, "")),
                        len(screen.eligible_ids),
                        screen.median,
                        screen.percentiles.get(row.security_id) if mid == screen.metric else None,
                    ]
                )


def export_observations(path: Path, series: Series, rows: list[Observation], as_of: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "as_of",
                "series_id",
                "name",
                "kind",
                "definition",
                "frequency",
                "geography",
                "unit",
                "currency",
                "denomination",
                "market",
                "basis",
                "quote_base",
                "quote_counter",
                "quote_base_regime",
                "quote_counter_regime",
                "purpose",
                "index_base",
                "id",
                "observed",
                "released",
                "value",
                "scale",
                "source",
                "verified",
                "revision",
                "supersedes",
                "reason",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    as_of,
                    series.id,
                    *(
                        _safe_text_cell(v)
                        for v in (
                            series.name,
                            series.kind,
                            series.definition,
                            series.frequency,
                            series.geography,
                            series.unit,
                            series.currency,
                            series.denomination,
                            series.market,
                            series.basis,
                            series.quote_base,
                            series.quote_counter,
                            series.quote_base_regime,
                            series.quote_counter_regime,
                            series.purpose,
                            series.index_base,
                        )
                    ),
                    r.id,
                    r.observed,
                    r.released,
                    r.value_text,
                    r.scale,
                    _safe_text_cell(r.source),
                    r.verified,
                    r.revision,
                    r.supersedes_id,
                    _safe_text_cell(r.reason),
                ]
            )


def link_scenario_input(
    conn: sqlite3.Connection,
    *,
    issuer_id: str,
    scenario_id: str,
    series_id: str,
    observation_id: str,
    as_of: str,
    key: str,
    rationale: str,
) -> str:
    """Explicit corporate assumption revision, not an automatic macro forecast."""
    from vanguard.application.forecast import revise_scenario
    from vanguard.domain.engine.forecast import KEY_GROWTH, KEY_INTEREST_RATE, Assumption

    series = market_repo.get_series(conn, series_id)
    active = market_repo.observations(conn, series_id, as_of=as_of)
    obs = next((o for o in active if o.id == observation_id), None)
    if obs is None or obs.value is None or not usable(obs, as_of) or not rationale.strip():
        raise ValueError("Select an active verified released observation and provide rationale")
    if series.unit != "fraction" or (key, series.kind) not in (
        (KEY_INTEREST_RATE, "interest"),
        (KEY_GROWTH, "gdp"),
        (KEY_GROWTH, "inflation"),
    ):
        raise ValueError("Only explicit interest or growth fraction assumptions supported")
    if (key == KEY_INTEREST_RATE and obs.value < 0) or (key == KEY_GROWTH and obs.value <= -1):
        raise ValueError("Value outside supported forecast assumption domain")
    issuer = companies_repo.get_issuer(conn, issuer_id)
    if issuer.model_type != "corporate" or not any(
        s.id == scenario_id for s in forecast_repo.list_scenarios(conn, issuer_id)
    ):
        raise ValueError("Select an existing corporate forecast scenario")
    prior = forecast_repo.latest_scenario_revision(conn, scenario_id)
    if prior is None:
        raise ValueError("Run the corporate forecast first")
    source = f"Owner-selected macro assumption: {series.name}; observation {obs.id}; observed {obs.observed}; released {obs.released}; exact {obs.value} {series.unit}; source {obs.source}; rationale {rationale}"
    assumptions = forecast_repo.load_assumptions(conn, prior.id)
    # Explicitly replace every period override for this key, leaving other assumptions unchanged.
    assumptions = [a for a in assumptions if a.key != key]
    assumptions.append(Assumption(key, obs.value, "fraction", "manual", source, "Owner", "*"))
    bundle = revise_scenario(
        conn,
        scenario_id,
        issuer_id,
        assumptions=assumptions,
        financing_events=forecast_repo.load_financing_events(conn, prior.id),
        reason=source,
        horizon=prior.horizon,
    )
    return bundle.revision.id
