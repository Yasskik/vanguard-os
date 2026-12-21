-- Level 06: Credit analysis — borrower dossier, facilities, DSCR runs (additive)
CREATE TABLE credit_dossier (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    lending_label TEXT NOT NULL CHECK (lending_label IN ('Hypothetical','Actual')),
    purpose TEXT NOT NULL DEFAULT '',
    currency TEXT NOT NULL DEFAULT '',
    collateral_notes TEXT NOT NULL DEFAULT '',
    seniority TEXT NOT NULL DEFAULT '',
    borrower_profile TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX idx_credit_dossier_issuer ON credit_dossier(issuer_id);

CREATE TABLE credit_facility (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    name TEXT NOT NULL DEFAULT 'Facility',
    principal_text TEXT,
    currency TEXT NOT NULL DEFAULT '',
    draw_date TEXT NOT NULL DEFAULT '',
    instalments INTEGER,
    frequency TEXT NOT NULL DEFAULT 'annual'
        CHECK (frequency IN ('annual','semi-annual','quarterly','monthly')),
    rate_type TEXT NOT NULL DEFAULT 'fixed'
        CHECK (rate_type IN ('fixed','variable')),
    annual_rate_text TEXT,
    rate_basis TEXT NOT NULL DEFAULT 'nominal_div_m',
    amortization_type TEXT NOT NULL DEFAULT 'equal_principal'
        CHECK (amortization_type IN (
            'equal_principal','annuity','interest_only','balloon_amortizing','custom'
        )),
    balloon_text TEXT,
    grace_periods INTEGER NOT NULL DEFAULT 0,
    rounding_mode TEXT NOT NULL DEFAULT 'none'
        CHECK (rounding_mode IN ('none','contract_2dp')),
    source_or_rationale TEXT NOT NULL DEFAULT '',
    revision_no INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_credit_facility_dossier ON credit_facility(dossier_id);

CREATE TABLE credit_fee (
    id TEXT PRIMARY KEY NOT NULL,
    facility_id TEXT NOT NULL REFERENCES credit_facility(id),
    kind TEXT NOT NULL CHECK (kind IN ('upfront','periodic','exit','refinance')),
    amount_text TEXT,
    percent_text TEXT,
    timing TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_credit_fee_facility ON credit_fee(facility_id);

CREATE TABLE credit_rate_path (
    id TEXT PRIMARY KEY NOT NULL,
    facility_id TEXT NOT NULL REFERENCES credit_facility(id),
    period_index INTEGER NOT NULL,
    annual_rate_text TEXT,
    reference TEXT NOT NULL DEFAULT '',
    margin_text TEXT,
    source TEXT NOT NULL DEFAULT '',
    UNIQUE(facility_id, period_index)
);

CREATE TABLE credit_custom_principal (
    id TEXT PRIMARY KEY NOT NULL,
    facility_id TEXT NOT NULL REFERENCES credit_facility(id),
    period_index INTEGER NOT NULL,
    principal_text TEXT,
    rationale TEXT NOT NULL DEFAULT '',
    UNIQUE(facility_id, period_index)
);

CREATE TABLE credit_refinance (
    id TEXT PRIMARY KEY NOT NULL,
    scenario_revision_id TEXT REFERENCES scenario_revision(id),
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    old_facility_id TEXT NOT NULL REFERENCES credit_facility(id),
    refinance_date TEXT NOT NULL DEFAULT '',
    repaid_amount_text TEXT,
    new_facility_id TEXT REFERENCES credit_facility(id),
    fee_text TEXT,
    rationale TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE credit_adjustment (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    scenario_revision_id TEXT REFERENCES scenario_revision(id),
    period_label TEXT NOT NULL DEFAULT '',
    amount_text TEXT,
    description TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    rationale TEXT NOT NULL DEFAULT '',
    recurrence TEXT NOT NULL DEFAULT 'one-off'
        CHECK (recurrence IN ('recurring','one-off')),
    author TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_credit_adj_dossier ON credit_adjustment(dossier_id);

CREATE TABLE credit_covenant (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    name TEXT NOT NULL,
    metric TEXT NOT NULL DEFAULT 'DSCR',
    operator TEXT NOT NULL DEFAULT '>='
        CHECK (operator IN ('>=','<=','>','<','=')),
    threshold_text TEXT,
    source TEXT NOT NULL DEFAULT '',
    source_date TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_credit_covenant_dossier ON credit_covenant(dossier_id);

CREATE TABLE credit_run (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    scenario_revision_id TEXT REFERENCES scenario_revision(id),
    forecast_run_id TEXT REFERENCES forecast_run(id),
    case_name TEXT NOT NULL DEFAULT 'Base',
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale','Draft')),
    input_hash TEXT NOT NULL,
    model_version TEXT NOT NULL,
    result_json TEXT NOT NULL DEFAULT '{}',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    stale INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_credit_run_dossier ON credit_run(dossier_id);

CREATE TABLE credit_snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    dossier_id TEXT NOT NULL REFERENCES credit_dossier(id),
    run_id TEXT REFERENCES credit_run(id),
    lending_label TEXT NOT NULL DEFAULT 'Hypothetical',
    assumptions_json TEXT NOT NULL DEFAULT '{}',
    as_of TEXT NOT NULL DEFAULT '',
    pdf_path TEXT NOT NULL DEFAULT '',
    csv_path TEXT NOT NULL DEFAULT '',
    xlsx_path TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL DEFAULT '',
    model_version TEXT NOT NULL DEFAULT '',
    registry_version TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_credit_snapshot_dossier ON credit_snapshot(dossier_id);
