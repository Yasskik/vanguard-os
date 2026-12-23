"""Exports from verified immutable opportunity snapshots, never from live calculations."""

from __future__ import annotations

import csv
import html
import io
import sqlite3
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

from vanguard.domain.engine.opportunity import canonical
from vanguard.infrastructure.db import transaction
from vanguard.infrastructure.repositories import opportunity_repo as repo


def display(value: Any, percent: bool = False) -> str:
    if value is None:
        return "N/A"
    number = Decimal(str(value))
    return f"{number * 100:.2f}%" if percent else f"{number:,.4f}".rstrip("0").rstrip(".")


def _escape(value: object) -> str:
    return html.escape(str(value if value is not None else "N/A")).replace("\n", "<br>")


def _csv_text(value: object) -> str:
    # Never allow owner-supplied strings to become spreadsheet formulas.
    s = str(value if value is not None else "N/A")
    return (
        "'" + s
        if s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t", "\r", "\n"))
        else s
    )


def _flatten(value: Any, prefix: str = "") -> list[tuple[str, Any]]:
    if isinstance(value, dict):
        return [r for key, child in value.items() for r in _flatten(child, f"{prefix}.{key}")]
    if isinstance(value, list):
        return [r for i, child in enumerate(value) for r in _flatten(child, f"{prefix}[{i}]")]
    return [(prefix.lstrip("."), value)]


def csv_bytes(data: dict[str, Any]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(
        [
            "Asset",
            "Scenario",
            "Availability",
            "Status",
            "Quantity",
            "Residual cash",
            "Terminal wealth",
            "HPR fraction",
            "Local HPR fraction",
            "Annualized fraction",
            "Real fraction",
            "Warnings",
        ]
    )
    for row in data["results"]["rows"]:
        writer.writerow(
            [
                *[_csv_text(row[k]) for k in ("name", "scenario", "access", "status")],
                *[
                    row[k] if row[k] is not None else "N/A"
                    for k in (
                        "quantity",
                        "residual",
                        "terminal",
                        "hpr",
                        "local_hpr",
                        "annualized",
                        "real",
                    )
                ],
                _csv_text("; ".join(row["warnings"])),
            ]
        )
    writer.writerow([])
    writer.writerow(["Scenario", "Stock", "Alternative", "Spread pp", "Break-even exit", "Warning"])
    for row in data["results"]["relative"]:
        writer.writerow(
            [
                *[_csv_text(row[k]) for k in ("scenario", "stock", "benchmark")],
                row["spread"] if row["spread"] is not None else "N/A",
                row["break_even"] if row["break_even"] is not None else "N/A",
                _csv_text(row["warning"]),
            ]
        )
    writer.writerow([])
    writer.writerow(["Frozen record path", "Value (exact data; text escaped for spreadsheets)"])
    for key, value in _flatten(data):
        writer.writerow([_csv_text(key), _csv_text(value)])
    return stream.getvalue().encode("utf-8-sig")


def pdf_bytes(data: dict[str, Any]) -> bytes:
    c = data["inputs"]
    p = [
        '<html><body style="font-family:sans-serif;font-size:10pt;color:#1c2330">',
        '<h1 style="color:#781D35">VANGUARD OS | Opportunity Desk</h1>',
        f"<h2>{_escape(data['title'])}</h2><p>{_escape(data['workspace_kind'].upper())} · Frozen revision {data['revision_no']} · Hypothetical; not investment advice.</p>",
        f"<p>Analysis: {_escape(c['as_of'])} · Horizon: {_escape(c['start'])} to {_escape(c['end'])}<br>Equal budget: {_escape(c['budget'])} {_escape(c['base_currency'])} / {_escape(c['base_regime'])}<br>Owner assessment: {_escape(c['owner_view'])}</p>",
        "<p>Income is retained as base cash; no assumed reinvestment. All returns are conditional on entered assumptions and access. Annualized ACT/365; local HPR excludes base residual cash.</p>",
        '<h3>Scenario results</h3><table border="1" cellspacing="0" cellpadding="4" width="100%"><tr><th>Instrument / access</th><th>Scenario / status</th><th>Terminal wealth</th><th>Net HPR</th><th>Real HPR</th></tr>',
    ]
    for r in data["results"]["rows"]:
        p.append(
            f"<tr><td>{_escape(r['name'])}<br>{_escape(r['access'])}</td><td>{_escape(r['scenario'])}<br>{_escape(r['status'])}</td><td>{display(r['terminal'])}</td><td>{display(r['hpr'], True)}</td><td>{display(r['real'], True)}</td></tr>"
        )
    p.append("</table><h3>Relative comparison</h3>")
    for r in data["results"]["relative"]:
        p.append(
            f"<p>{_escape(r['scenario'])} · {_escape(r['stock'])} vs {_escape(r['benchmark'])}: {display(r['spread'])} pp; break-even sale price {display(r['break_even'])}. {_escape(r['warning'])}</p>"
        )
    p.append("<h3>Result details and limitations</h3>")
    for r in data["results"]["rows"]:
        p.append(
            f"<p><b>{_escape(r['name'])} · {_escape(r['scenario'])}</b><br>Quantity: {display(r['quantity'])}; residual: {display(r['residual'])}; net cash flows: {display(r['flows_base'])}; Local: {display(r['local_hpr'], True)}; Annualized: {display(r['annualized'], True)}<br>{_escape('; '.join(r['warnings']))}</p>"
        )
    p.append("<h3>Input assumptions and source identifiers</h3>")

    def compact(value: Any, prefix: str = "") -> list[tuple[str, str]]:
        if isinstance(value, dict) and {
            "value",
            "source",
            "as_of",
            "kind",
            "observation_id",
        } <= set(value):
            if value["value"] is None:
                return [(prefix, "N/A")]
            return [
                (
                    prefix,
                    f"{value['value']} · {value['kind']} · {value['as_of']} · {value['source']}"
                    + (f" · ID {value['observation_id']}" if value["observation_id"] else ""),
                )
            ]
        if isinstance(value, dict):
            return [
                r
                for key, child in value.items()
                if key != "id"
                for r in compact(child, f"{prefix}.{key}".lstrip("."))
            ]
        if isinstance(value, list):
            return [
                r for i, child in enumerate(value) for r in compact(child, f"{prefix}[{i + 1}]")
            ]
        return [(prefix, str(value))] if value not in (None, "") else []

    for label, rate in zip(("Adverse", "Base", "Favorable"), c["inflation"], strict=True):
        p.append(
            f"<p>{_escape(label)} inflation: {_escape(compact(rate)[0][1] if rate else 'N/A')}</p>"
        )
    for a in c["assets"]:
        p.append(
            f"<h4>{_escape(a['name'])}</h4><table border='1' cellspacing='0' cellpadding='3' width='100%'>"
        )
        for key, value in compact(a):
            p.append(
                f"<tr><td width='30%'>{_escape(key.replace('_', ' '))}</td><td>{_escape(value)}</td></tr>"
            )
        p.append("</table>")
    p.append(
        "<h3>Frozen source evidence</h3><p>Full captured local valuation and observation records and exact formula traces are provided in the CSV and JSON companions.</p>"
    )
    for key, record in data["evidence"].items():
        p.append(
            f"<h4>{_escape(key)}</h4><p>Linked valuation: {_escape((record.get('valuation') or {}).get('id'))}<br>Observation IDs: {_escape(', '.join(record.get('observations', {})))}</p>"
        )
    p.append(
        f"<p>Snapshot: {_escape(data['id'])}<br>Input SHA-256: {_escape(data['input_sha256'])}<br>Evidence SHA-256: {_escape(data['evidence_sha256'])}<br>Result SHA-256: {_escape(data['result_sha256'])}<br>Revision reason: {_escape(data['reason'])}</p></body></html>"
    )
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setResolution(96)
    writer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(14, 14, 14, 14),
        )
    )
    writer.setTitle("VANGUARD OS — Frozen opportunity comparison")
    doc = QTextDocument()
    doc.setHtml("".join(p))
    doc.print_(writer)
    del writer
    body = bytes(buffer.data().data())
    buffer.close()
    if not body.startswith(b"%PDF"):
        raise ValueError("PDF generation failed")
    return body


def frozen_artifacts(conn: sqlite3.Connection, snapshot: repo.Snapshot) -> dict[str, bytes]:
    with transaction(conn):
        snap = repo.get(conn, snapshot.id)
        bodies = repo.artifacts(conn, snap)
        if not bodies:
            data = snap.data()
            bodies = {
                "csv": csv_bytes(data),
                "json": (canonical(data) + "\n").encode(),
                "pdf": pdf_bytes(data),
            }
            repo.store_artifacts(conn, snap, bodies)
        return bodies


def export(conn: sqlite3.Connection, snapshot: repo.Snapshot, parent: Path) -> Path:
    bodies = frozen_artifacts(conn, snapshot)
    target = parent / f"opportunity-{snapshot.id[:12]}-{uuid4().hex[:8]}"
    target.mkdir(mode=0o700, exist_ok=False)
    for kind, body in bodies.items():
        with (target / f"comparison.{kind}").open("xb") as handle:
            handle.write(body)
    return target
