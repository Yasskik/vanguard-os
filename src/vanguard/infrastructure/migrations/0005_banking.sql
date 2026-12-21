-- Level 05: Banking profile, stress, equity valuation (additive)
CREATE TABLE bank_profile (
    issuer_id TEXT PRIMARY KEY NOT NULL REFERENCES issuer(id),
    institution_variant TEXT NOT NULL DEFAULT 'conventional_bank'
        CHECK (institution_variant IN (
            'conventional_bank','islamic_participation','insurance','corporate','other'
        )),
    mapping_evidence_note TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE bank_mapping_evidence (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    raw_label TEXT NOT NULL,
    mapped_account TEXT NOT NULL,
    evidence_source TEXT NOT NULL DEFAULT '',
    definition TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_bank_mapping_issuer ON bank_mapping_evidence(issuer_id);

CREATE TABLE bank_stress_run (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    scenario_revision_id TEXT REFERENCES scenario_revision(id),
    case_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale','Draft')),
    input_hash TEXT NOT NULL,
    model_version TEXT NOT NULL,
    base_fact_revision_ids_json TEXT NOT NULL DEFAULT '[]',
    result_json TEXT NOT NULL DEFAULT '{}',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    stale INTEGER NOT NULL DEFAULT 0,
    capital_projection_status TEXT NOT NULL DEFAULT 'Unsupported',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_bank_stress_issuer ON bank_stress_run(issuer_id);

CREATE TABLE bank_valuation_input (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    method TEXT NOT NULL CHECK (method IN ('DDM','RI','PB','PE','ALL')),
    ke_text TEXT,
    ke_source TEXT NOT NULL DEFAULT '',
    ke_currency TEXT NOT NULL DEFAULT '',
    ke_basis TEXT NOT NULL DEFAULT 'nominal',
    ke_date TEXT NOT NULL DEFAULT '',
    g_text TEXT,
    dividend_forecasts_json TEXT NOT NULL DEFAULT '[]',
    ri_inputs_json TEXT NOT NULL DEFAULT '{}',
    terminal_assumption TEXT NOT NULL DEFAULT '',
    shares_text TEXT,
    shares_date TEXT NOT NULL DEFAULT '',
    price_text TEXT,
    price_date TEXT NOT NULL DEFAULT '',
    price_currency TEXT NOT NULL DEFAULT '',
    override_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE bank_valuation_run (
    id TEXT PRIMARY KEY NOT NULL,
    valuation_input_id TEXT NOT NULL REFERENCES bank_valuation_input(id),
    status TEXT NOT NULL CHECK (status IN ('Ready','Qualified','Blocked','N/A','Stale','Draft')),
    input_hash TEXT NOT NULL,
    result_json TEXT NOT NULL DEFAULT '{}',
    stale INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_bank_val_run_input ON bank_valuation_run(valuation_input_id);

CREATE TABLE bank_peer_input (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    peer_name TEXT NOT NULL,
    metric TEXT NOT NULL CHECK (metric IN ('PB','PE')),
    value_text TEXT,
    as_of TEXT NOT NULL DEFAULT '',
    period_label TEXT NOT NULL DEFAULT '',
    share_class TEXT NOT NULL DEFAULT '',
    currency TEXT NOT NULL DEFAULT '',
    definition TEXT NOT NULL DEFAULT '',
    inclusion_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_bank_peer_issuer ON bank_peer_input(issuer_id);

CREATE TABLE bank_snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    kind TEXT NOT NULL CHECK (kind IN ('profile','stress','valuation','full')),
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

CREATE INDEX idx_bank_snapshot_issuer ON bank_snapshot(issuer_id);
