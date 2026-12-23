"""Research workbench orchestration. Sources are explicit, bounded, and snapshotted."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from vanguard import __version__
from vanguard.domain.engine.market import iso_day
from vanguard.domain.engine.registry import REGISTRY_VERSION
from vanguard.domain.research import EvidenceRef, ThesisInput
from vanguard.infrastructure.repositories import research_repo as repo
from vanguard.infrastructure.repositories import trace_repo
from vanguard.infrastructure.repositories.portfolio_repo import workspace_kind

# All SQL choices are internal literals; never interpolate user-provided table names.
QUERIES = {
    "statement": """SELECT r.*,p.period_start,p.period_end,p.period_type,p.scope,p.basis,p.issuer_id
                    FROM statement_revision r JOIN period p ON p.id=r.period_id WHERE p.issuer_id=?""",
    "calculation": "SELECT * FROM calculation_run WHERE issuer_id=?",
    "forecast": """SELECT f.* FROM forecast_run f JOIN scenario_revision sr ON sr.id=f.scenario_revision_id
                   JOIN scenario s ON s.id=sr.scenario_id WHERE s.issuer_id=?""",
    "valuation": """SELECT r.* FROM valuation_run r JOIN valuation_input i ON i.id=r.valuation_input_id
                    WHERE i.issuer_id=?""",
    "bank_stress": "SELECT * FROM bank_stress_run WHERE issuer_id=?",
    "bank_valuation": """SELECT r.* FROM bank_valuation_run r JOIN bank_valuation_input i ON i.id=r.valuation_input_id
                         WHERE i.issuer_id=?""",
    "credit": """SELECT r.* FROM credit_run r JOIN credit_dossier d ON d.id=r.dossier_id
                 WHERE d.issuer_id=?""",
    "portfolio": "SELECT * FROM portfolio_snapshot WHERE portfolio_id=?",
    "macro_observation": "SELECT * FROM research_observation WHERE series_id=?",
    "market_observation": """SELECT o.* FROM research_observation o JOIN research_series s ON s.id=o.series_id
                             JOIN security k ON k.id=s.security_id WHERE k.issuer_id=? AND s.kind='price'""",
    "document": """SELECT DISTINCT d.* FROM source_document d LEFT JOIN document_link l ON l.document_id=d.id
                   WHERE d.issuer_id=? OR l.issuer_id=?""",
}
ALLOWED = {
    "equity": (
        "statement",
        "calculation",
        "forecast",
        "valuation",
        "market_observation",
        "document",
    ),
    "bank": ("statement", "bank_stress", "bank_valuation", "market_observation", "document"),
    "credit": ("statement", "credit", "forecast", "document"),
    "portfolio": ("portfolio",),
    "macro": ("macro_observation",),
}
AI_DISCLOSURE = (
    "VANGUARD OS was developed with AI assistance. This report contains only local, selected "
    "records and analyst-entered judgments; no automated investment recommendation."
)


@dataclass(frozen=True)
class Subject:
    id: str
    label: str


@dataclass(frozen=True)
class EvidenceOption:
    kind: str
    record_id: str
    label: str


def subjects(conn: sqlite3.Connection, kind: str) -> list[Subject]:
    if kind == "portfolio":
        from vanguard.infrastructure.repositories.portfolio_repo import list_portfolios

        return [Subject(p.id, p.name) for p in list_portfolios(conn)]
    if kind == "macro":
        return [
            Subject(r["id"], r["name"])
            for r in conn.execute(
                "SELECT id,name FROM research_series WHERE security_id IS NULL ORDER BY name,id"
            )
        ]
    if kind not in ("equity", "bank", "credit"):
        raise ValueError("Invalid research type")
    rows = conn.execute(
        "SELECT id,code,legal_name_en,model_type FROM issuer WHERE archived_at IS NULL ORDER BY code,id"
    )
    return [
        Subject(r["id"], f"{r['code'] or r['id']} · {r['legal_name_en']}")
        for r in rows
        if kind == "credit"
        or (kind == "bank" and r["model_type"] == "bank")
        or (kind == "equity" and r["model_type"] == "corporate")
    ]


def _records(conn: sqlite3.Connection, subject_id: str, kind: str) -> list[dict[str, Any]]:
    params = (subject_id, subject_id) if kind == "document" else (subject_id,)
    return [dict(r) for r in conn.execute(QUERIES[kind], params)]


def options(conn: sqlite3.Connection, kind: str, subject_id: str) -> list[EvidenceOption]:
    if subject_id not in {s.id for s in subjects(conn, kind)}:
        return []
    out = []
    for typ in ALLOWED[kind]:
        for r in reversed(_records(conn, subject_id, typ)):
            detail = (
                r.get("period_end")
                or r.get("as_of")
                or r.get("observed")
                or r.get("publication_date")
                or r.get("created_at")
                or ""
            )
            label = r.get("original_name") or r.get("case_name") or r.get("status") or ""
            out.append(
                EvidenceOption(
                    typ,
                    r["id"],
                    f"{typ.replace('_', ' ').title()} · {detail} · {label} · {r['id'][:12]}",
                )
            )
    return out


def _fetch(conn: sqlite3.Connection, query: str, params: tuple[object, ...]) -> dict[str, Any]:
    r = conn.execute(query, params).fetchone()
    if r is None:
        raise ValueError("Referenced source or model dependency is missing")
    return dict(r)


def _source(
    conn: sqlite3.Connection, source_id: str, as_of: str, warnings: list[str]
) -> dict[str, Any]:
    r = _fetch(conn, "SELECT * FROM source_document WHERE id=?", (source_id,))
    if not r["publication_date"]:
        warnings.append("Source publication date absent; historical availability not verified")
    elif r["publication_date"] > as_of:
        raise ValueError("Source was published after the selected coverage date")
    # Keep immutable source hash, locator, title and dates. Do not expose local vault paths.
    r.pop("managed_path", None)
    return r


def _statement(
    conn: sqlite3.Connection, row: dict[str, Any], coverage: str, warnings: list[str]
) -> dict[str, Any]:
    if row["period_end"] > coverage:
        raise ValueError("Statement period follows coverage date")
    facts = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM fact WHERE revision_id=? ORDER BY account_id,id", (row["id"],)
        )
    ]
    checks = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM validation_result WHERE revision_id=? ORDER BY check_id,id", (row["id"],)
        )
    ]
    ids = {f["source_id"] for f in facts if f["source_id"]}
    if row["source_id"]:
        ids.add(row["source_id"])
    if not ids:
        warnings.append("No source document linked to statement")
    if any(c["severity"] == "critical" and c["status"] != "Ready" for c in checks):
        warnings.append("BLOCK: unresolved critical statement validation")
    if not facts:
        warnings.append("BLOCK: statement revision has no facts")
    if row["status"] != "Ready":
        warnings.append(f"Statement revision status: {row['status']}")
    if any(f["value_state"] in ("Entered", "Review", "Invalid") for f in facts):
        warnings.append("Statement includes unverified/invalid facts")
    return {
        "record": row,
        "facts": facts,
        "checks": checks,
        "sources": [_source(conn, i, coverage, warnings) for i in sorted(ids)],
    }


def _statement_by_id(
    conn: sqlite3.Connection, revision_id: str, coverage: str, warnings: list[str]
) -> dict[str, Any]:
    r = _fetch(
        conn,
        """SELECT r.*,p.issuer_id,p.period_start,p.period_end,p.period_type,p.scope,p.basis
                         FROM statement_revision r JOIN period p ON p.id=r.period_id WHERE r.id=?""",
        (revision_id,),
    )
    return _statement(conn, r, coverage, warnings)


def _model_dependencies(
    conn: sqlite3.Connection, typ: str, r: dict[str, Any], coverage: str, warnings: list[str]
) -> dict[str, Any]:
    dep: dict[str, Any] = {}
    if typ == "valuation":
        dep["valuation_input"] = _fetch(
            conn, "SELECT * FROM valuation_input WHERE id=?", (r["valuation_input_id"],)
        )
        forecast = _fetch(conn, "SELECT * FROM forecast_run WHERE id=?", (r["forecast_run_id"],))
        dep["forecast"] = forecast
        dep["forecast_dependencies"] = _model_dependencies(
            conn, "forecast", forecast, coverage, warnings
        )
        if forecast["stale"] or forecast["status"] not in ("Ready", "Qualified"):
            warnings.append("BLOCK: upstream forecast not current/usable")
    if typ == "bank_valuation":
        dep["bank_valuation_input"] = _fetch(
            conn, "SELECT * FROM bank_valuation_input WHERE id=?", (r["valuation_input_id"],)
        )
    if typ in ("forecast", "bank_stress", "credit") and r.get("scenario_revision_id"):
        rev_id = r["scenario_revision_id"]
        dep["scenario_revision"] = _fetch(
            conn, "SELECT * FROM scenario_revision WHERE id=?", (rev_id,)
        )
        dep["assumptions"] = [
            dict(a)
            for a in conn.execute(
                "SELECT * FROM assumption WHERE scenario_revision_id=? ORDER BY key,period",
                (rev_id,),
            )
        ]
        dep["financing_events"] = [
            dict(a)
            for a in conn.execute(
                "SELECT * FROM financing_event WHERE scenario_revision_id=? ORDER BY year,id",
                (rev_id,),
            )
        ]
        if any(not a["source_or_rationale"] for a in dep["assumptions"]):
            warnings.append("At least one scenario assumption lacks source/rationale")
    if typ == "credit":
        # Dossier can be edited. Do not falsely assert current facility values were the run's inputs.
        warnings.append(
            "Credit memo uses preserved run result; current facilities not copied as historical inputs"
        )
        if r.get("forecast_run_id"):
            dep["forecast"] = _fetch(
                conn, "SELECT * FROM forecast_run WHERE id=?", (r["forecast_run_id"],)
            )
            dep["forecast_dependencies"] = _model_dependencies(
                conn, "forecast", dep["forecast"], coverage, warnings
            )
            if dep["forecast"]["stale"] or dep["forecast"]["status"] not in ("Ready", "Qualified"):
                warnings.append("BLOCK: upstream forecast not current/usable")
    rev_ids: set[str] = set()
    for col in ("historical_revision_ids_json", "base_fact_revision_ids_json", "revision_ids_json"):
        if r.get(col):
            rev_ids.update(json.loads(r[col]))
    if "scenario_revision" in dep:
        rev_ids.update(json.loads(dep["scenario_revision"]["base_revision_ids_json"]))
    dep["statements"] = [_statement_by_id(conn, i, coverage, warnings) for i in sorted(rev_ids)]
    if typ in ("forecast", "bank_stress", "calculation") and not rev_ids:
        warnings.append(
            "Saved model does not include statement revision lineage; select source revisions separately"
        )
    for s in dep["statements"]:
        if s["record"]["status"] not in ("Ready", "Qualified"):
            warnings.append("BLOCK: model uses a non-current or non-usable statement")
    if typ == "calculation":
        dep["calculation_results"] = [
            dict(x)
            for x in conn.execute(
                "SELECT * FROM calculation_result WHERE run_id=? ORDER BY period_end,metric_id",
                (r["id"],),
            )
        ]
        if not dep["calculation_results"]:
            warnings.append("BLOCK: calculation run has no results")
        elif any(x["status"] not in ("Ready", "Qualified") for x in dep["calculation_results"]):
            warnings.append(
                "Calculation run includes unavailable/blocked metrics; individual statuses retained"
            )
    for d in (r, *(v for v in dep.values() if isinstance(v, dict))):
        for key in ("price_date", "wacc_date", "ke_date", "shares_date"):
            if d.get(key) and d[key] > coverage:
                warnings.append(f"BLOCK: {key} exceeds research coverage date")
    return dep


def capture(conn: sqlite3.Connection, inp: ThesisInput, ref: EvidenceRef) -> dict[str, Any]:
    if ref.kind not in ALLOWED[inp.kind]:
        raise ValueError("Evidence type is not valid for this research template")
    # Verify actual subject ownership by the same constrained query driving the selector.
    r = next(
        (r for r in _records(conn, inp.subject_id, ref.kind) if r["id"] == ref.record_id), None
    )
    if r is None:
        raise ValueError("Evidence does not belong to selected research subject")
    warnings: list[str] = []
    status = str(r.get("status", "Ready"))
    content: dict[str, Any] = {"record": r}
    if ref.kind == "statement":
        content = _statement(conn, r, inp.coverage_date, warnings)
        if any(f["value_state"] == "Invalid" for f in content["facts"]):
            status = "Blocked"
    elif ref.kind == "document":
        content = {"record": _source(conn, r["id"], inp.coverage_date, warnings)}
        status = "Qualified"  # attachment alone is not a verified research calculation
    elif ref.kind in ("macro_observation", "market_observation"):
        if max(r["observed"], r["released"]) > inp.coverage_date:
            raise ValueError("Observation unavailable on coverage date")
        series = _fetch(conn, "SELECT * FROM research_series WHERE id=?", (r["series_id"],))
        current = conn.execute(
            "SELECT id FROM research_observation WHERE series_id=? AND observed=? AND released<=? ORDER BY revision DESC LIMIT 1",
            (r["series_id"], r["observed"], inp.coverage_date),
        ).fetchone()
        content["series"] = series
        if not r["verified"] or r["value_text"] is None or not r["source"].strip():
            status = "Blocked"
            warnings.append("Observation missing/unverified")
        if current is None or current["id"] != r["id"]:
            status = "Stale"
            warnings.append("Observation superseded as of coverage date")
        if (
            ref.kind == "market_observation"
            and (iso_day(inp.coverage_date) - iso_day(r["observed"])).days > 7
        ):
            status = "Stale"
            warnings.append("Price observation exceeds seven-day freshness")
    elif ref.kind == "portfolio":
        if repo.digest(r["body_json"].encode()) != r["sha256"]:
            raise ValueError("Portfolio snapshot integrity mismatch")
        if r["as_of"] != inp.coverage_date:
            status = "Stale"
            warnings.append("Portfolio snapshot date does not match coverage")
        content["snapshot"] = json.loads(r["body_json"])
        content["record"] = {k: v for k, v in r.items() if k != "body_json"}
        snap = content["snapshot"]
        if snap["portfolio"]["id"] != inp.subject_id or snap["portfolio"][
            "workspace_kind"
        ] != workspace_kind(conn):
            raise ValueError("Portfolio snapshot subject/workspace mismatch")
        for lineage in snap.get("observation_lineage", []):
            obs = lineage["observation"]
            current = conn.execute(
                "SELECT id FROM research_observation WHERE series_id=? AND observed=? AND released<=? ORDER BY revision DESC LIMIT 1",
                (obs["series_id"], obs["observed"], inp.coverage_date),
            ).fetchone()
            if current is None or current["id"] != obs["id"]:
                warnings.append(
                    "BLOCK: portfolio snapshot observation now superseded, re-freeze in Portfolio"
                )

        nav = next((t for t in snap["traces"] if t["metric"] == "PF.NAV"), None)
        if nav is None or nav["status"] != "Ready" or nav["value"] is None:
            status = "Blocked"
        if any(t["status"] not in ("Ready", "Qualified") for t in snap["traces"]):
            warnings.append("Portfolio includes unavailable calculations; statuses preserved")
        warnings.extend(snap["issues"])
    else:
        if r.get("stale"):
            status = "Stale"
        content["dependencies"] = _model_dependencies(
            conn, ref.kind, r, inp.coverage_date, warnings
        )
        if r.get("warnings_json"):
            warnings.extend(str(x) for x in json.loads(r["warnings_json"]))
    if ref.kind in (
        "portfolio",
        "forecast",
        "valuation",
        "bank_stress",
        "bank_valuation",
        "calculation",
    ):
        source_body = (
            content.get("snapshot", {})
            if ref.kind == "portfolio"
            else json.loads(r.get("policy_json") or "{}")
            if ref.kind == "calculation"
            else json.loads(r.get("result_json") or "{}")
        )
        expected = source_body.get("formula_trace_digests")
        if expected is not None:
            content["formula_trace_digests"] = list(
                trace_repo.verify_links(conn, ref.kind, ref.record_id, expected)
            )
        else:
            content["formula_trace_note"] = "Legacy result; no captured universal formula trace."
    if status not in ("Ready", "Qualified"):
        warnings.append(f"BLOCK: selected record status is {status}")
    if any(w.startswith("BLOCK:") for w in warnings):
        status = "Blocked"
    elif warnings and status == "Ready":
        status = "Qualified"
    return {"ref": asdict(ref), "status": status, "warnings": warnings, "data": content}


def preview(conn: sqlite3.Connection, inp: ThesisInput, *, draft: bool) -> dict[str, Any]:
    inp.validate(draft=draft)
    subject = next((s for s in subjects(conn, inp.kind) if s.id == inp.subject_id), None)
    if not subject:
        raise ValueError("Select an active subject within the current workspace")
    selected = [capture(conn, inp, e) for e in inp.evidence]
    warnings = [
        f"{e['ref']['kind']} {e['ref']['record_id']}: {w}" for e in selected for w in e["warnings"]
    ]
    if not selected:
        warnings.append("No evidence selected")
    if not any(e.direction == "For" for e in inp.evidence) or not any(
        e.direction == "Against" for e in inp.evidence
    ):
        warnings.append("Supporting and contradicting evidence not both supplied")
    if inp.kind in ("equity", "bank") and not any(
        e.kind == "market_observation" for e in inp.evidence
    ):
        warnings.append("No dated reference market price selected")
    if inp.kind == "equity" and not any(
        e.kind in ("statement", "calculation", "forecast", "valuation") for e in inp.evidence
    ):
        warnings.append("No financial/model evidence selected")
    if inp.kind == "bank" and not any(
        e.kind in ("statement", "bank_stress", "bank_valuation") for e in inp.evidence
    ):
        warnings.append("No bank financial/model evidence selected")
    if inp.kind == "credit" and not any(e.kind == "credit" for e in inp.evidence):
        warnings.append("No credit model run selected")
    if not draft and any(e["status"] == "Blocked" for e in selected):
        raise ValueError(
            "Critical, stale or unverified evidence blocks a frozen review; save a Draft instead"
        )
    status = "Draft" if draft else ("Qualified" if warnings else "Ready")
    return {
        "schema": 1,
        "app_version": __version__,
        "registry_version": REGISTRY_VERSION,
        "workspace_kind": workspace_kind(conn),
        "workspace_id": str(
            conn.execute("SELECT value FROM workspace_meta WHERE key='workspace_id'").fetchone()[0]
        ),
        "subject": asdict(subject),
        "input": asdict(inp),
        "status": status,
        "warnings": warnings,
        "evidence": selected,
        "disclosure": AI_DISCLOSURE,
        "methodology": "Selected local evidence only. Model runs may be prepared retrospectively; not a point-in-time backtest.",
    }


def save_version(
    conn: sqlite3.Connection, inp: ThesisInput, *, draft: bool, thesis_id: str | None = None
) -> repo.Version:
    data = preview(conn, inp, draft=draft)
    ids = sorted(
        {digest for e in data["evidence"] for digest in e["data"].get("formula_trace_digests", [])}
    )
    data["formula_trace_digests"] = ids
    v = repo.save(
        conn,
        thesis_id=thesis_id,
        kind=inp.kind,
        subject_id=inp.subject_id,
        title=inp.title,
        coverage_date=inp.coverage_date,
        review_date=inp.review_date,
        status=data["status"],
        data=data,
        reason=inp.revision_reason,
    )

    for digest in ids:
        trace_repo.load_payload(conn, digest)
        conn.execute(
            "INSERT INTO formula_trace_link(snapshot_kind,snapshot_id,digest) VALUES (?,?,?)",
            ("research", v.id, digest),
        )
    return v


def safe_cell(value: object) -> str:
    s = str(value if value is not None else "N/A")
    return (
        "'" + s
        if (s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t", "\r", "\n")))
        and not _numeric(s)
        else s
    )


def _numeric(s: str) -> bool:
    from decimal import Decimal, InvalidOperation

    try:
        return Decimal(s).is_finite()
    except InvalidOperation:
        return False


def flatten(value: Any, prefix: str = "") -> list[tuple[str, object]]:
    """Full exact primitive values, including fields stored as JSON strings."""
    result: list[tuple[str, object]] = []
    if isinstance(value, dict):
        for k, v in value.items():
            name = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, str) and str(k).endswith("_json"):
                try:
                    v = json.loads(v)
                except (ValueError, TypeError):
                    pass
            result.extend(flatten(v, name))
    elif isinstance(value, (tuple, list)):
        for i, v in enumerate(value):
            result.extend(flatten(v, f"{prefix}[{i}]"))
    else:
        result.append((prefix, value))
    return result


def csv_bytes(v: repo.Version) -> bytes:
    data = v.data()
    sio = io.StringIO(newline="")
    writer = csv.writer(sio, lineterminator="\n")
    writer.writerow(("version_id", "snapshot_sha256", "workspace", "status", "field", "value"))
    for name, value in flatten(data):
        writer.writerow(
            (v.id, v.sha256, data["workspace_kind"], v.status, safe_cell(name), safe_cell(value))
        )
    return sio.getvalue().encode("utf-8")


def freeze_artifacts(conn: sqlite3.Connection, v: repo.Version) -> None:
    from vanguard.infrastructure.research_pdf import pdf_bytes

    if v.status == "Draft":
        # Draft PDF is allowed, but clearly marked, and still immutable.
        pass
    for kind, body in (
        ("json", v.body_json.encode()),
        ("csv", csv_bytes(v)),
        ("pdf", pdf_bytes(v)),
    ):
        repo.store_artifact(conn, v, kind, body)


def export_bundle(conn: sqlite3.Connection, v: repo.Version, folder: Path) -> Path:
    artifacts = repo.artifacts(conn, v)
    if set(artifacts) != {"pdf", "csv", "json"}:
        raise ValueError("Version has no complete immutable artifact bundle")
    target = folder / f"VANGUARD_{v.id}_v{v.version_no}"
    target.mkdir(exist_ok=False)
    for kind, body in artifacts.items():
        (target / f"research.{kind}").write_bytes(body)
    manifest = {
        "version_id": v.id,
        "snapshot_sha256": v.sha256,
        "status": v.status,
        "artifacts": {f"research.{k}": repo.digest(b) for k, b in artifacts.items()},
    }
    (target / "manifest.json").write_text(repo.canonical(manifest), encoding="utf-8")
    return target
