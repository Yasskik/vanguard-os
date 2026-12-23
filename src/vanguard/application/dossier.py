"""Research Dossier draft, immutable A4 PDF + companion CSV/XLSX export, and verification."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from vanguard.application.financials import FinancialsView, build_financials_view
from vanguard.domain.engine.trace import metric_trace
from vanguard.infrastructure.export import export_financials_companion, safe_report_stem
from vanguard.infrastructure.pdf_report import DossierRenderInput, render_dossier_pdf
from vanguard.infrastructure.repositories import trace_repo
from vanguard.infrastructure.repositories.analysis_repo import (
    DossierRecord,
    DossierVersionRecord,
    create_dossier,
    list_dossier_versions,
    list_dossiers,
    save_dossier_version,
)

ALLOWED_VIEW_LABELS = ("No view", "Watchlist", "Constructive", "Cautious", "Hold", "Buy", "Sell")


@dataclass(frozen=True)
class ExportedDossierBundle:
    dossier: DossierRecord
    version: DossierVersionRecord
    pdf_path: Path
    csv_path: Path
    xlsx_path: Path
    manifest_path: Path
    pdf_sha256: str


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _serialize_view_snapshot(view: FinancialsView) -> str:
    payload = {
        "issuer_code": (view.issuer.code or view.issuer.id),
        "mode": view.mode,
        "registry_version": view.registry_version,
        "revision_ids": view.revision_ids,
        "input_hash": view.input_hash,
        "periods": view.period_ends,
        "metrics": [
            {
                "period_end": m.period_end,
                "metric_id": m.metric_id,
                "value": format(m.value, "f") if m.value is not None else None,
                "status": m.status.value,
                "unit": m.unit,
            }
            for m in view.metrics
        ],
    }
    return json.dumps(payload, sort_keys=True)


def save_draft_dossier(
    conn: sqlite3.Connection,
    *,
    view: FinancialsView,
    title: str,
    author: str,
    coverage_date: str,
    thesis: str,
    limitations: str,
    conclusion: str,
    view_label: str = "No view",
    dossier_id: str | None = None,
    evidence: list[dict[str, str]] | None = None,
) -> tuple[DossierRecord, DossierVersionRecord]:
    if not view_label:
        view_label = "No view"
    if dossier_id is None:
        dos = create_dossier(
            conn, issuer_id=view.issuer.id, title=title, author=author, status="Draft"
        )
    else:
        existing = [d for d in list_dossiers(conn, view.issuer.id) if d.id == dossier_id]
        if not existing:
            raise ValueError(f"dossier not found: {dossier_id}")
        dos = existing[0]

    ver = save_dossier_version(
        conn,
        dossier_id=dos.id,
        coverage_date=coverage_date,
        thesis=thesis,
        evidence=evidence or [],
        limitations=limitations,
        conclusion=conclusion,
        view_label=view_label,
        revision_ids=view.revision_ids,
        snapshot_json=_serialize_view_snapshot(view),
        mark_snapshot=False,
    )
    return dos, ver


def export_dossier_snapshot(
    conn: sqlite3.Connection,
    *,
    workspace_dir: Path,
    view: FinancialsView,
    title: str,
    author: str,
    coverage_date: str,
    thesis: str,
    limitations: str,
    conclusion: str,
    view_label: str = "No view",
    dossier_id: str | None = None,
    evidence: list[dict[str, str]] | None = None,
) -> ExportedDossierBundle:
    """Create an immutable versioned A4 PDF + companion CSV/XLSX snapshot."""
    if not view_label:
        view_label = "No view"
    if dossier_id is None:
        dos = create_dossier(
            conn, issuer_id=view.issuer.id, title=title, author=author, status="Snapshot"
        )
    else:
        existing = [d for d in list_dossiers(conn, view.issuer.id) if d.id == dossier_id]
        if not existing:
            raise ValueError(f"dossier not found: {dossier_id}")
        dos = existing[0]

    prev_versions = list_dossier_versions(conn, dos.id)
    next_v = (prev_versions[0].version_no + 1) if prev_versions else 1

    out_dir = workspace_dir / "reports" / dos.id / f"v{next_v}"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{safe_report_stem(view.issuer.code or view.issuer.id)}_dossier_v{next_v}"
    pdf_path = out_dir / f"{stem}.pdf"
    csv_path = out_dir / f"{stem}_metrics.csv"
    xlsx_path = out_dir / f"{stem}_workbook.xlsx"
    manifest_path = out_dir / "manifest.json"

    render_dossier_pdf(
        pdf_path,
        DossierRenderInput(
            title=title,
            author=author,
            coverage_date=coverage_date,
            thesis=thesis,
            limitations=limitations,
            conclusion=conclusion,
            view_label=view_label,
            status_label="Snapshot",
            is_demo=bool(
                (view.issuer.code or view.issuer.id)
                and "DEMO" in (view.issuer.code or view.issuer.id).upper()
            ),
            evidence_notes=evidence or [],
            view=view,
        ),
    )

    export_financials_companion(
        csv_path,
        xlsx_path,
        issuer_code=(view.issuer.code or view.issuer.id),
        period_ends=view.period_ends,
        statement_rows=view.statement_rows,
        metrics=view.metrics,
        sources_by_id=view.sources_by_id,
    )

    pdf_hash = _sha256(pdf_path)
    csv_hash = _sha256(csv_path)
    xlsx_hash = _sha256(xlsx_path)

    rel_pdf = str(pdf_path.relative_to(workspace_dir)).replace("\\", "/")
    archived = (
        *tuple(metric_trace(metric) for metric in view.metrics),
        *view.statement_traces.values(),
    )
    trace_digests = sorted({trace_repo.archive(conn, t) for t in archived})
    manifest_obj = {
        "formula_trace_digests": trace_digests,
        "dossier_id": dos.id,
        "version_no": next_v,
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "issuer_code": (view.issuer.code or view.issuer.id),
        "revision_ids": view.revision_ids,
        "registry_version": view.registry_version,
        "view_label": view_label,
        "files": {
            "pdf": {"path": rel_pdf, "sha256": pdf_hash},
            "csv": {
                "path": str(csv_path.relative_to(workspace_dir)).replace("\\", "/"),
                "sha256": csv_hash,
            },
            "xlsx": {
                "path": str(xlsx_path.relative_to(workspace_dir)).replace("\\", "/"),
                "sha256": xlsx_hash,
            },
        },
    }
    manifest_text = json.dumps(manifest_obj, indent=2, sort_keys=True)
    manifest_path.write_text(manifest_text, encoding="utf-8")

    # Mark immutable PDF and manifest read-only (0o444)
    os.chmod(pdf_path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    os.chmod(manifest_path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

    ver = save_dossier_version(
        conn,
        dossier_id=dos.id,
        coverage_date=coverage_date,
        thesis=thesis,
        evidence=evidence or [],
        limitations=limitations,
        conclusion=conclusion,
        view_label=view_label,
        revision_ids=view.revision_ids,
        snapshot_json=_serialize_view_snapshot(view),
        pdf_path=rel_pdf,
        pdf_sha256=pdf_hash,
        manifest_json=manifest_text,
        mark_snapshot=True,
    )
    for trace in archived:
        trace_repo.link(conn, "dossier", ver.id, trace)
    return ExportedDossierBundle(
        dossier=dos,
        version=ver,
        pdf_path=pdf_path,
        csv_path=csv_path,
        xlsx_path=xlsx_path,
        manifest_path=manifest_path,
        pdf_sha256=pdf_hash,
    )


def verify_dossier_snapshot(workspace_dir: Path, ver: DossierVersionRecord) -> tuple[bool, str]:
    if not ver.pdf_path:
        return False, "Draft version has no exported PDF snapshot."
    pdf_abs = workspace_dir / ver.pdf_path
    if not pdf_abs.is_file():
        return False, f"Snapshot PDF missing: {ver.pdf_path}"
    actual = _sha256(pdf_abs)
    if actual != ver.pdf_sha256:
        return False, f"SHA-256 mismatch: expected {ver.pdf_sha256[:12]}, got {actual[:12]}"
    return True, f"Verified intact (SHA-256 {actual[:12]}...)"


def has_newer_revisions(
    conn: sqlite3.Connection, issuer_id: str, ver: DossierVersionRecord
) -> bool:
    current_view = build_financials_view(conn, issuer_id, mode="restated", persist_run=False)
    return set(current_view.revision_ids) != set(ver.revision_ids)
