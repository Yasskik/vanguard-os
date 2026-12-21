-- Migration 0002_companies_evidence: Level 02 Companies, Evidence Vault, Data Desk
CREATE TABLE issuer (
    id TEXT PRIMARY KEY NOT NULL,
    code TEXT UNIQUE,
    legal_name_en TEXT NOT NULL,
    legal_name_ar TEXT NOT NULL DEFAULT '',
    sector TEXT NOT NULL,
    model_type TEXT NOT NULL DEFAULT 'corporate',
    domicile TEXT NOT NULL DEFAULT '',
    listing_status TEXT NOT NULL DEFAULT 'listed',
    fiscal_year_end TEXT NOT NULL DEFAULT '12-31',
    reporting_framework TEXT NOT NULL DEFAULT 'IFRS',
    reporting_currency TEXT NOT NULL,
    accounting_basis TEXT NOT NULL DEFAULT 'as-reported',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    archived_at TEXT
);

CREATE TABLE issuer_alias (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    alias TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    UNIQUE(issuer_id, alias_norm)
);

CREATE INDEX idx_issuer_alias_norm ON issuer_alias(alias_norm);

CREATE TABLE security (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    share_class TEXT NOT NULL DEFAULT 'Common',
    isin TEXT,
    nominal_value TEXT,
    listing_date TEXT,
    archived_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE security_identifier (
    id TEXT PRIMARY KEY NOT NULL,
    security_id TEXT NOT NULL REFERENCES security(id),
    exchange TEXT NOT NULL,
    ticker TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT
);

CREATE INDEX idx_sec_ident_exch_ticker ON security_identifier(exchange, ticker);

CREATE TABLE watchlist_item (
    security_id TEXT PRIMARY KEY NOT NULL REFERENCES security(id),
    added_at TEXT NOT NULL
);

ALTER TABLE source_document ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE source_document ADD COLUMN media_type TEXT NOT NULL DEFAULT 'application/octet-stream';
ALTER TABLE source_document ADD COLUMN managed_path TEXT NOT NULL DEFAULT '';
ALTER TABLE source_document ADD COLUMN issuer_id TEXT REFERENCES issuer(id);
ALTER TABLE source_document ADD COLUMN publication_date TEXT;
ALTER TABLE source_document ADD COLUMN period_label TEXT;
ALTER TABLE source_document ADD COLUMN language TEXT NOT NULL DEFAULT 'en';
ALTER TABLE source_document ADD COLUMN source_note TEXT NOT NULL DEFAULT '';

CREATE TABLE document_link (
    id TEXT PRIMARY KEY NOT NULL,
    document_id TEXT NOT NULL REFERENCES source_document(id),
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    locator_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE account_definition (
    id TEXT PRIMARY KEY NOT NULL,
    label_en TEXT NOT NULL,
    label_ar TEXT NOT NULL DEFAULT '',
    statement_kind TEXT NOT NULL,
    sign_rule TEXT NOT NULL DEFAULT 'natural',
    taxonomy_version TEXT NOT NULL DEFAULT '1.0'
);

CREATE TABLE account_alias (
    id TEXT PRIMARY KEY NOT NULL,
    alias TEXT NOT NULL,
    alias_norm TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES account_definition(id),
    mapping_version TEXT NOT NULL DEFAULT '1.0',
    UNIQUE(alias_norm, mapping_version)
);

CREATE TABLE period (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    scope TEXT NOT NULL,
    basis TEXT NOT NULL,
    UNIQUE(issuer_id, period_start, period_end, period_type, scope, basis)
);

CREATE TABLE statement_revision (
    id TEXT PRIMARY KEY NOT NULL,
    period_id TEXT NOT NULL REFERENCES period(id),
    source_id TEXT REFERENCES source_document(id),
    revision_no INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Draft','Blocked','Qualified','Ready','Superseded')),
    reason TEXT NOT NULL DEFAULT '',
    supersedes_id TEXT REFERENCES statement_revision(id),
    created_at TEXT NOT NULL,
    UNIQUE(period_id, revision_no)
);

CREATE TABLE fact (
    id TEXT PRIMARY KEY NOT NULL,
    revision_id TEXT NOT NULL REFERENCES statement_revision(id),
    account_id TEXT REFERENCES account_definition(id),
    raw_label TEXT NOT NULL,
    value_text TEXT,
    value_state TEXT NOT NULL CHECK (value_state IN ('Missing','NotApplicable','Entered','Review','Verified','Invalid','Superseded')),
    scale INTEGER NOT NULL DEFAULT 1,
    currency TEXT NOT NULL,
    denomination TEXT NOT NULL DEFAULT '',
    source_id TEXT REFERENCES source_document(id),
    source_locator TEXT NOT NULL DEFAULT '',
    mapping_version TEXT NOT NULL DEFAULT '1.0',
    notes TEXT NOT NULL DEFAULT '',
    CHECK (
        (value_state = 'Missing' AND value_text IS NULL)
        OR (value_state = 'NotApplicable')
        OR (value_state NOT IN ('Missing', 'NotApplicable') AND value_text IS NOT NULL)
    )
);

CREATE INDEX idx_fact_revision ON fact(revision_id);

CREATE TABLE import_batch (
    id TEXT PRIMARY KEY NOT NULL,
    document_id TEXT REFERENCES source_document(id),
    issuer_id TEXT REFERENCES issuer(id),
    status TEXT NOT NULL CHECK (status IN ('staged','committed','cancelled')),
    row_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE validation_result (
    id TEXT PRIMARY KEY NOT NULL,
    revision_id TEXT NOT NULL REFERENCES statement_revision(id),
    check_id TEXT NOT NULL,
    status TEXT NOT NULL,
    difference_text TEXT,
    tolerance_text TEXT,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE stale_marker (
    id TEXT PRIMARY KEY NOT NULL,
    issuer_id TEXT NOT NULL REFERENCES issuer(id),
    source_revision_id TEXT NOT NULL REFERENCES statement_revision(id),
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);
