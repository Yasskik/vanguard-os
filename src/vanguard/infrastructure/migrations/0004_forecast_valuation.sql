-- Level 04: Forecasting scenarios and corporate valuation (additive)
CREATE TABLE scenario (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('Base','Adverse','Favorable','Custom')),
    created_at TEXT NOT NULL
);

CREATE INDEX idx_scenario_issuer ON scenario(issuer_id);

CREATE TABLE scenario_revision (
    id TEXT PRIMARY KEY NOT NULL,
    scenario_id TEXT NOT NULL REFERENCES scenario(id),
    revision_no INTEGER NOT NULL,
    base_revision_ids_json TEXT NOT NULL DEFAULT '[]',
    base_year TEXT NOT NULL,
    horizon INTEGER NOT NULL DEFAULT 5,
    model_version TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(scenario_id, revision_no)
);

CREATE TABLE assumption (
    id TEXT PRIMARY KEY NOT NULL,
    scenario_revision_id TEXT NOT NULL REFERENCES scenario_revision(id),
    key TEXT NOT NULL,
    period TEXT NOT NULL DEFAULT '*',
    value_text TEXT,
    unit TEXT NOT NULL DEFAULT '',
    basis TEXT NOT NULL DEFAULT 'manual',
    source_or_rationale TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    UNIQUE(scenario_revision_id, key, period)
);

CREATE INDEX idx_assumption_rev ON assumption(scenario_revision_id);

CREATE TABLE financing_event (
    id TEXT PRIMARY KEY NOT NULL,
    scenario_revision_id TEXT NOT NULL REFERENCES scenario_revision(id),
    year TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('draw','repayment','equity')),
    amount_text TEXT NOT NULL,
    rate_text TEXT NOT NULL DEFAULT '0',
    reason TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_financing_rev ON financing_event(scenario_revision_id);

CREATE TABLE forecast_run (
    id TEXT PRIMARY KEY NOT NULL,
    scenario_revision_id TEXT NOT NULL REFERENCES scenario_revision(id),
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale','Draft')),
    input_hash TEXT NOT NULL,
    model_version TEXT NOT NULL,
    historical_revision_ids_json TEXT NOT NULL DEFAULT '[]',
    stale INTEGER NOT NULL DEFAULT 0,
    result_json TEXT NOT NULL DEFAULT '{}',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_forecast_run_rev ON forecast_run(scenario_revision_id);

CREATE TABLE valuation_input (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    scenario_revision_id TEXT NOT NULL REFERENCES scenario_revision(id),
    wacc_text TEXT,
    wacc_source TEXT NOT NULL DEFAULT '',
    wacc_currency TEXT NOT NULL DEFAULT '',
    wacc_basis TEXT NOT NULL DEFAULT 'nominal',
    wacc_date TEXT NOT NULL DEFAULT '',
    g_text TEXT,
    terminal_method TEXT NOT NULL DEFAULT 'gordon' CHECK (terminal_method IN ('gordon','exit_multiple','both')),
    exit_multiple_text TEXT,
    normalize_terminal INTEGER NOT NULL DEFAULT 0,
    bridge_json TEXT NOT NULL DEFAULT '{}',
    shares_text TEXT,
    shares_date TEXT NOT NULL DEFAULT '',
    price_text TEXT,
    price_date TEXT NOT NULL DEFAULT '',
    price_currency TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE valuation_run (
    id TEXT PRIMARY KEY NOT NULL,
    valuation_input_id TEXT NOT NULL REFERENCES valuation_input(id),
    forecast_run_id TEXT NOT NULL REFERENCES forecast_run(id),
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale','Draft')),
    input_hash TEXT NOT NULL,
    result_json TEXT NOT NULL DEFAULT '{}',
    stale INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_valuation_run_input ON valuation_run(valuation_input_id);

CREATE TABLE model_snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('forecast','valuation')),
    run_id TEXT NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    title TEXT NOT NULL DEFAULT '',
    assumptions_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL DEFAULT '{}',
    pdf_path TEXT NOT NULL DEFAULT '',
    pdf_sha256 TEXT NOT NULL DEFAULT '',
    csv_path TEXT NOT NULL DEFAULT '',
    xlsx_path TEXT NOT NULL DEFAULT '',
    manifest_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_model_snapshot_issuer ON model_snapshot(issuer_id);
