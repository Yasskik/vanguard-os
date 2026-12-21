-- Level 08: immutable portfolio definitions, event ledger, reconciliations and report snapshots.
CREATE TABLE portfolio (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL UNIQUE,
    workspace_kind TEXT NOT NULL CHECK (workspace_kind IN ('demo','real')),
    account TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    base_regime TEXT NOT NULL,
    method TEXT NOT NULL CHECK(method='weighted_average'),
    fx_purpose TEXT NOT NULL,
    max_age INTEGER NOT NULL CHECK(max_age BETWEEN 0 AND 365)
);
CREATE TABLE portfolio_instrument (
    portfolio_id TEXT NOT NULL REFERENCES portfolio(id),
    security_id TEXT NOT NULL REFERENCES security(id),
    asset_type TEXT NOT NULL CHECK(asset_type IN ('equity','etf')),
    currency TEXT NOT NULL,
    regime TEXT NOT NULL,
    price_series_id TEXT REFERENCES research_series(id),
    PRIMARY KEY (portfolio_id,security_id)
);
CREATE TABLE portfolio_event (
    id TEXT PRIMARY KEY,
    portfolio_id TEXT NOT NULL REFERENCES portfolio(id),
    effective TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK(sequence>0),
    kind TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT '',
    regime TEXT NOT NULL DEFAULT '',
    security_id TEXT REFERENCES security(id),
    quantity_text TEXT,
    price_text TEXT,
    amount_text TEXT,
    fee_text TEXT NOT NULL DEFAULT '0',
    target_currency TEXT NOT NULL DEFAULT '',
    target_regime TEXT NOT NULL DEFAULT '',
    target_amount_text TEXT,
    source TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL CHECK(state IN ('Verified','Review','Unsupported')),
    reversal_of TEXT UNIQUE REFERENCES portfolio_event(id),
    UNIQUE(portfolio_id,effective,sequence)
);
CREATE INDEX idx_portfolio_event_date ON portfolio_event(portfolio_id,effective,sequence);
CREATE TABLE portfolio_flow_boundary (
    id TEXT PRIMARY KEY NOT NULL,
    portfolio_id TEXT NOT NULL REFERENCES portfolio(id),
    event_id TEXT NOT NULL UNIQUE REFERENCES portfolio_event(id),
    before_text TEXT NOT NULL,
    after_text TEXT NOT NULL,
    source TEXT NOT NULL
);
CREATE TABLE portfolio_reconciliation (
    id TEXT PRIMARY KEY NOT NULL,
    portfolio_id TEXT NOT NULL REFERENCES portfolio(id),
    effective TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('cash','holding')),
    key TEXT NOT NULL,
    regime TEXT NOT NULL DEFAULT '',
    expected_text TEXT NOT NULL,
    source TEXT NOT NULL
);
CREATE TABLE portfolio_snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    portfolio_id TEXT NOT NULL REFERENCES portfolio(id),
    as_of TEXT NOT NULL,
    body_json TEXT NOT NULL,
    sha256 TEXT NOT NULL
);
