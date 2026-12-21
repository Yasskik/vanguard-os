"""Branded offline PDF renderer for a frozen research body, with no live queries."""

from __future__ import annotations

import html
from typing import Any

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

from vanguard.domain.research import TEMPLATES
from vanguard.infrastructure.repositories.research_repo import Version


def esc(value: object) -> str:
    return html.escape(str(value if value is not None else "N/A")).replace("\n", "<br>")


def _paragraphs(p: list[str], title: str, text: object) -> None:
    p.append(f"<h3>{esc(title)}</h3><p>{esc(text or 'Not supplied')}</p>")


def _selected_rows(e: dict[str, Any]) -> list[tuple[str, object, object, object]]:
    d = e["data"]
    r = d["record"]
    rows: list[tuple[str, object, object, object]] = []
    if "facts" in d:
        for fact in d["facts"]:
            rows.append(
                (
                    fact["account_id"] or fact["raw_label"],
                    fact["value_text"],
                    f"{fact['currency']} ×{fact['scale']}",
                    f"{fact['value_state']} · {fact['source_locator'] or 'locator unavailable'}",
                )
            )
    if "series" in d:
        rows.append(
            (
                d["series"]["name"],
                r["value_text"],
                f"{d['series']['unit']} ×{r['scale']}",
                f"Observed {r['observed']} · released {r['released']}",
            )
        )
    if "snapshot" in d:
        for t in d["snapshot"]["traces"]:
            rows.append((t["metric"], t["value"], t["unit"], t["status"]))
    for m in d.get("dependencies", {}).get("calculation_results", []):
        rows.append(
            (m["metric_id"], m["value_text"], m["unit"], f"{m['period_end']} · {m['status']}")
        )
    if "result_json" in r:
        import json

        from vanguard.application.research import flatten

        result = json.loads(r["result_json"])
        for name, value in flatten(result):
            # Present meaningful numeric/availability outputs as stored; full details in companion.
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                or (isinstance(value, str) and len(value) <= 65 and any(c.isdigit() for c in value))
            ):
                rows.append((name, value, "As stored; see field definitions", r.get("status", "")))
            elif value is None:
                rows.append((name, None, "", r.get("status", "")))
    return rows


def pdf_bytes(v: Version) -> bytes:
    data: dict[str, Any] = v.data()
    i = data["input"]
    labels = TEMPLATES[i["kind"]]
    state = f"{data['workspace_kind'].upper()} · {v.status.upper()}"
    if data["workspace_kind"] == "demo":
        state += " — SYNTHETIC, NOT ACTUAL RESEARCH"
    p = [
        '<html><body style="font-family: sans-serif; font-size: 10pt; color:#15202B;">',
        '<h1 style="color:#781D35;">VANGUARD OS</h1>',
        f'<p style="color:#781D35;font-weight:bold;">{esc(state)}</p>',
        f"<h2>{esc(v.title)}</h2><p>{esc(data['subject']['label'])} · {esc(i['kind'].title())} research</p>",
        (
            f"<p>Analyst: {esc(i['author'])}<br>Coverage: {esc(v.coverage_date)} · Review: {esc(v.review_date)}<br>"
            f"Version {v.version_no} · Owner verdict: {esc(i['verdict'])}<br>App {esc(data['app_version'])} · registry {esc(data['registry_version'])}</p>"
        ),
        f"<p>Snapshot ID: {esc(v.id)}<br>SHA-256: {esc(v.sha256)}</p>",
    ]
    _paragraphs(p, "Executive thesis", i["thesis"])
    for key, label in zip(("section1", "section2", "section3"), labels, strict=True):
        _paragraphs(p, label, i[key])
    for key, label in (
        ("conclusion", "Analyst conclusion"),
        ("limitations", "Material limitations"),
        ("triggers", "Review triggers"),
        ("revision_reason", "Reason for revision"),
    ):
        _paragraphs(p, label, i[key])
    _paragraphs(
        p,
        "Quality and warnings",
        "\n".join(data["warnings"]) or "No additional warnings from selected evidence",
    )
    _paragraphs(p, "Methodology", data["methodology"])
    p.append("<h2>Evidence appendix</h2>")
    for e in data["evidence"]:
        ref, r = e["ref"], e["data"]["record"]
        p.append(
            f"<h3>{esc(ref['direction'])} · {esc(ref['kind'].replace('_', ' ').title())}</h3>"
            f"<p>Record ID: {esc(ref['record_id'])} · {esc(e['status'])}<br>{esc(ref['note'])}</p>"
        )
        for k in (
            "period_end",
            "observed",
            "released",
            "as_of",
            "model_version",
            "registry_version",
            "input_hash",
            "sha256",
            "original_name",
            "publication_date",
            "source",
            "source_note",
            "source_locator",
            "created_at",
        ):
            if r.get(k):
                p.append(f"<p>{esc(k)}: {esc(r[k])}</p>")
        sources = e["data"].get("sources", [])
        for s in e["data"].get("dependencies", {}).get("statements", []):
            sources += s.get("sources", [])
        for s in sources:
            p.append(
                f"<p>Source: {esc(s['original_name'])} · {esc(s['publication_date'])}<br>ID: {esc(s['id'])}<br>SHA-256: {esc(s['sha256'])}</p>"
            )
        lineage = e["data"].get("snapshot", {}).get("observation_lineage", [])
        for line in lineage[:30]:
            obs, series = line["observation"], line["series"]
            p.append(
                f"<p>Observation: {esc(series['name'])} · {esc(obs['observed'])} (released {esc(obs['released'])}) · {esc(obs['value_text'])} ×{esc(obs['scale'])} {esc(series['unit'])}<br>Source: {esc(obs['source'])}<br>ID: {esc(obs['id'])}</p>"
            )
        if len(lineage) > 30:
            p.append(
                f"<p>First 30 of {len(lineage)} observation records shown; complete lineage in CSV/JSON.</p>"
            )
        assumptions = e["data"].get("dependencies", {}).get("assumptions", [])
        if assumptions:
            p.append("<h4>Selected model assumptions</h4>")
            for a in assumptions[:30]:
                p.append(
                    f"<p>{esc(a['key'])} · {esc(a['period'])}: {esc(a['value_text'])} {esc(a['unit'])}<br>Source/rationale: {esc(a['source_or_rationale'])}</p>"
                )
            if len(assumptions) > 30:
                p.append(
                    f"<p>First 30 of {len(assumptions)} shown; full assumptions in companion.</p>"
                )
        for w in e["warnings"]:
            p.append(f"<p>{esc(w)}</p>")
        rows = _selected_rows(e)
        if rows:
            p.append(
                '<table width="100%" border="1" cellspacing="0" cellpadding="3"><tr><th>Field</th><th>Exact value</th><th>Unit / basis</th><th>Status / date</th></tr>'
            )
            for row in rows[:75]:
                p.append("<tr>" + "".join(f"<td>{esc(value)}</td>" for value in row) + "</tr>")
            p.append("</table>")
            if len(rows) > 75:
                p.append(
                    f"<p>First 75 of {len(rows)} values shown. Complete field-level snapshot and source lineage in companion CSV/JSON.</p>"
                )
    p.append(
        f"<h3>Disclosure</h3><p>{esc(data['disclosure'])}</p><p>Full exact records and model assumptions: immutable companion CSV/JSON, verified against snapshot SHA-256. No accounting or regulatory compliance claim.</p></body></html>"
    )
    doc = QTextDocument()
    doc.setHtml("".join(p))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(16, 16, 16, 16), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    writer.setTitle(v.title)
    writer.setCreator("VANGUARD OS 0.9.0")
    doc.print_(writer)
    del writer
    body = bytes(buffer.data().data())
    buffer.close()
    if not body.startswith(b"%PDF"):
        raise ValueError("PDF generation failed")
    return body
