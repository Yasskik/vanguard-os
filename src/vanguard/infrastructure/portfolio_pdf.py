"""Generate a local PDF solely from the immutable, verified portfolio snapshot."""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

from vanguard.infrastructure.repositories.portfolio_repo import Snapshot


def write_portfolio_pdf(path: Path, snapshot: Snapshot) -> str:
    if hashlib.sha256(snapshot.body_json.encode()).hexdigest() != snapshot.sha256:
        raise ValueError("Snapshot integrity mismatch")
    data = json.loads(snapshot.body_json)
    p = data["portfolio"]

    def esc(x: object) -> str:
        return html.escape(str(x if x is not None else "N/A"))

    parts = [
        '<html><body style="font-family: sans-serif; font-size: 10pt; color:#161A20;">',
        '<h1 style="color:#781D35;">VANGUARD OS</h1><h2>Portfolio performance snapshot</h2>',
        f"<p><b>{esc(p['name'])} — {esc(p['workspace_kind'].upper())}</b><br>Account: {esc(p['account'])}<br>As of {esc(data['end'])} · start {esc(data['start'])} · base {esc(p['base_currency'])} / {esc(p['base_regime'])} · weighted-average cost</p>",
        f"<p>Snapshot ID: {esc(snapshot.id)}<br>SHA-256: {esc(snapshot.sha256)}<br>Model version: {esc(data['model_version'])}</p>",
        '<h3>Calculated values</h3><table border="1" cellspacing="0" cellpadding="4" width="100%"><tr><th>Metric</th><th>Exact value</th><th>Unit</th><th>Status</th></tr>',
    ]
    for t in data["traces"]:
        parts.append(
            f"<tr><td>{esc(t['metric'])}</td><td>{esc(t['value'])}</td><td>{esc(t['unit'])}</td><td>{esc(t['status'])}</td></tr>"
        )
    parts.append("</table><h3>Cash balances</h3>")
    for c in data["cash"]:
        parts.append(f"<p>{esc(c['currency'])} ({esc(c['regime'])}): {esc(c['balance'])}</p>")
    parts.append("<h3>Holdings and valuation coverage</h3>")
    for h in data["holdings"]:
        held = h["holding"]
        mark = h["mark"]
        parts.append(
            f"<p>Security: {esc(held['security_id'])} · units {esc(held['quantity'])} · cost basis {esc(held['basis'])}<br>Price {esc(mark['price'])} on {esc(mark['date'])} · {esc(mark['status'])}<br>Base value {esc(h['base_value'])} · {esc(mark['reason'])}<br>Source: {esc(mark['source'])}</p>"
        )
    parts.append(
        f"<p>Covered amount: {esc(data['covered_amount'])}. A covered amount is not a complete NAV.</p><h3>Warnings</h3>"
    )
    parts.extend(f"<p>{esc(i)}</p>" for i in data["issues"])
    parts.append("<h3>Risk and exposure</h3>")
    if not data["allocation"]:
        parts.append("<p>Allocation unavailable without complete positive NAV.</p>")
    else:
        parts.append(
            '<table cellspacing="0" cellpadding="3" border="1" width="100%"><tr><th>Dimension</th><th>Exposure</th><th>Base value</th><th>Share (fraction, rounded)</th></tr>'
        )
        from decimal import Decimal

        for a in data["allocation"]:
            share = format(Decimal(a["share"]), ".4f")
            parts.append(
                f"<tr><td>{esc(a['dimension'])}</td><td>{esc(a['label'])}</td><td>{esc(a['value'])}</td><td>{esc(share)}</td></tr>"
            )
        parts.append("</table>")
    parts.append("<h3>Observed NAV and calendar-month return</h3>")
    parts.append("<p>Observed dates only; missing marks are N/A, never interpolated.</p>")
    for day, value in data["sampled_nav"]:
        parts.append(f"<p>{esc(day)} · NAV {esc(value)}</p>")
    if not data["monthly_returns"]:
        parts.append("<p>No complete calendar month endpoints in the selected interval.</p>")
    for month, value in data["monthly_returns"]:
        parts.append(f"<p>{esc(month)} · exact month return (fraction) {esc(value)}</p>")
    parts.append("<h3>Formula lineage</h3>")
    for t in data["traces"]:
        parts.append(
            f"<p><b>{esc(t['metric'])}</b> {esc(t['formula'])}<br>{esc(t['substitution'])}<br>Result: {esc(t['value'])} {esc(t['unit'])} · {esc(t['status'])}<br>Trace: {esc(t['trace_id'])}</p>"
        )
        for op in t["operands"]:
            parts.append(
                f'<p style="margin-left:12px;">{esc(op["name"])}: {esc(op["value"])} {esc(op["unit"])} | {esc(op["date"])} | {esc(", ".join(op["source_ids"]))} | {esc(op["note"])}</p>'
            )
        parts.extend(f"<p>{esc(w)}</p>" for w in t["warnings"])
    parts.append("<h3>Statement reconciliation</h3>")
    for r in data["reconciliation"]:
        parts.append(
            f"<p>{esc(r['record']['effective'])} · {esc(r['record']['key'])} · statement {esc(r['record']['expected_text'])} · ledger {esc(r['actual'])} · difference {esc(r['difference'])} · source {esc(r['record']['source'])}</p>"
        )
    parts.append(
        f"<p>{esc(data['note'])} No GIPS claim; no investment recommendation.</p></body></html>"
    )
    doc = QTextDocument()
    doc.setHtml("".join(parts))
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(16, 16, 16, 16), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    writer.setTitle("VANGUARD OS portfolio performance snapshot")
    writer.setCreator("VANGUARD OS 0.8.0")
    doc.print_(writer)
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError("PDF generation failed")
    return hashlib.sha256(path.read_bytes()).hexdigest()
