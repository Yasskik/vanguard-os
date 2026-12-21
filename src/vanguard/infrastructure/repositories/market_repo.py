"""Storage for immutable market/macro series definitions and dated observations."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, replace
from decimal import Decimal
from uuid import uuid4

from vanguard.domain.engine.market import DenominationEvent, Observation, Series
from vanguard.infrastructure.audit import record_event

SERIES_COLUMNS = tuple(Series.__dataclass_fields__)
OBS_COLUMNS = tuple(Observation.__dataclass_fields__)


def create_series(conn: sqlite3.Connection, series: Series) -> Series:
    series.validate()
    series = replace(series, id=series.id or uuid4().hex)
    fields = asdict(series)
    conn.execute(
        f"INSERT INTO research_series ({', '.join(SERIES_COLUMNS)}) "
        f"VALUES ({', '.join('?' for _ in SERIES_COLUMNS)})",
        tuple(fields[k] for k in SERIES_COLUMNS),
    )
    record_event(
        conn,
        action="research.series.create",
        entity_type="research_series",
        entity_id=series.id,
        summary="Created observation definition",
    )
    return series


def list_series(
    conn: sqlite3.Connection, *, security_id: str | None = None, macro_only: bool = False
) -> list[Series]:
    sql = "SELECT * FROM research_series"
    params: tuple[str, ...] = ()
    if security_id is not None:
        sql += " WHERE security_id=?"
        params = (security_id,)
    elif macro_only:
        sql += " WHERE security_id IS NULL"
    return [Series(**dict(row)) for row in conn.execute(sql + " ORDER BY name,id", params)]


def get_series(conn: sqlite3.Connection, series_id: str) -> Series:
    row = conn.execute("SELECT * FROM research_series WHERE id=?", (series_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown observation series")
    return Series(**dict(row))


def _observation(row: sqlite3.Row) -> Observation:
    data = dict(row)
    data["verified"] = bool(data["verified"])
    return Observation(**data)


def observations(
    conn: sqlite3.Connection, series_id: str, *, as_of: str, history: bool = False
) -> list[Observation]:
    rows = conn.execute(
        """SELECT * FROM research_observation WHERE series_id=? AND observed<=?
           AND released<=? ORDER BY observed,revision""",
        (series_id, as_of, as_of),
    )
    items = [_observation(r) for r in rows]
    if history:
        return items
    active = {item.observed: item for item in items}
    return list(active.values())


def record_observation(
    conn: sqlite3.Connection, obs: Observation, *, as_of: str, revise: bool = False
) -> Observation:
    series = get_series(conn, obs.series_id)
    obs.validate(series, as_of)
    row = conn.execute(
        """SELECT * FROM research_observation WHERE series_id=? AND observed=?
           ORDER BY revision DESC LIMIT 1""",
        (obs.series_id, obs.observed),
    ).fetchone()
    prior = _observation(row) if row is not None else None
    if prior and not revise:
        raise ValueError("Duplicate observation; select explicit revision and supply reason")
    if revise and (prior is None or not obs.reason.strip()):
        raise ValueError("Revision requires original observation and reason")
    if prior and obs.released < prior.released:
        raise ValueError("Revision release predates previous release")
    obs = replace(
        obs,
        id=obs.id or uuid4().hex,
        revision=prior.revision + 1 if prior else 1,
        supersedes_id=prior.id if prior else None,
    )
    fields = asdict(obs)
    conn.execute(
        f"INSERT INTO research_observation ({', '.join(OBS_COLUMNS)}) "
        f"VALUES ({', '.join('?' for _ in OBS_COLUMNS)})",
        tuple(fields[k] for k in OBS_COLUMNS),
    )
    record_event(
        conn,
        action="research.observation.revise" if prior else "research.observation.add",
        entity_type="research_observation",
        entity_id=obs.id,
        summary="Revised observation" if prior else "Recorded observation",
    )
    return obs


def create_event(conn: sqlite3.Connection, event: DenominationEvent) -> DenominationEvent:
    event.validate()
    event = replace(event, id=event.id or uuid4().hex)
    conn.execute(
        """INSERT INTO denomination_event
           (id,currency,old_regime,new_regime,effective,new_per_old,source)
           VALUES (?,?,?,?,?,?,?)""",
        (
            event.id,
            event.currency,
            event.old_regime,
            event.new_regime,
            event.effective,
            str(event.new_per_old),
            event.source,
        ),
    )
    return event


def list_events(conn: sqlite3.Connection) -> list[DenominationEvent]:
    return [
        DenominationEvent(
            id=r["id"],
            currency=r["currency"],
            old_regime=r["old_regime"],
            new_regime=r["new_regime"],
            effective=r["effective"],
            new_per_old=Decimal(r["new_per_old"]),
            source=r["source"],
        )
        for r in conn.execute("SELECT * FROM denomination_event ORDER BY effective,id")
    ]


def save_screen(conn: sqlite3.Connection, name: str, filters: dict[str, str | int]) -> None:
    if not name.strip():
        raise ValueError("Screen name required")
    conn.execute(
        "INSERT INTO research_screen VALUES (?,?) "
        "ON CONFLICT(name) DO UPDATE SET filters_json=excluded.filters_json",
        (name.strip(), json.dumps(filters, sort_keys=True)),
    )


def list_screens(conn: sqlite3.Connection) -> dict[str, dict[str, str | int]]:
    return {
        str(r[0]): json.loads(r[1])
        for r in conn.execute("SELECT name,filters_json FROM research_screen ORDER BY name")
    }
