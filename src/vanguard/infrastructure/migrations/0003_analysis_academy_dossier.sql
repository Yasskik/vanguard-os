-- Migration 0003_analysis_academy_dossier: Level 03 Financials, Academy, First Dossier
CREATE TABLE calculation_run (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    revision_ids_json TEXT NOT NULL,
    policy_json TEXT NOT NULL DEFAULT '{}',
    registry_version TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_calc_run_issuer ON calculation_run(issuer_id);

CREATE TABLE calculation_result (
    id TEXT PRIMARY KEY NOT NULL,
    run_id TEXT NOT NULL REFERENCES calculation_run(id),
    metric_id TEXT NOT NULL,
    formula_version TEXT NOT NULL,
    period_end TEXT NOT NULL,
    value_text TEXT,
    unit TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale')),
    operands_json TEXT NOT NULL DEFAULT '[]',
    warnings_json TEXT NOT NULL DEFAULT '[]'
);

CREATE INDEX idx_calc_res_run ON calculation_result(run_id);

CREATE TABLE dossier (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    title TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('Draft','Snapshot')),
    created_at TEXT NOT NULL
);

CREATE TABLE dossier_version (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES dossier(id),
    version_no INTEGER NOT NULL,
    coverage_date TEXT NOT NULL,
    thesis TEXT NOT NULL DEFAULT '',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    limitations TEXT NOT NULL DEFAULT '',
    conclusion TEXT NOT NULL DEFAULT '',
    view_label TEXT NOT NULL DEFAULT 'No view' CHECK (view_label IN ('No view','Buy','Hold','Sell')),
    revision_ids_json TEXT NOT NULL DEFAULT '[]',
    snapshot_json TEXT NOT NULL DEFAULT '{}',
    pdf_path TEXT NOT NULL DEFAULT '',
    pdf_sha256 TEXT NOT NULL DEFAULT '',
    manifest_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    UNIQUE(dossier_id, version_no)
);

CREATE TABLE academy_progress (
    lesson_id TEXT PRIMARY KEY NOT NULL,
    content_version TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    bookmarked INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
