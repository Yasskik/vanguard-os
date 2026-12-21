-- Level 07: immutable observation definitions, revisions, explicit denomination events
CREATE TABLE research_series (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    definition TEXT NOT NULL,
    frequency TEXT NOT NULL,
    geography TEXT NOT NULL,
    unit TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT '',
    denomination TEXT NOT NULL DEFAULT '',
    security_id TEXT REFERENCES security(id),
    market TEXT NOT NULL DEFAULT '',
    basis TEXT NOT NULL DEFAULT '',
    quote_base TEXT NOT NULL DEFAULT '',
    quote_counter TEXT NOT NULL DEFAULT '',
    purpose TEXT NOT NULL DEFAULT '',
    index_base TEXT NOT NULL DEFAULT '',
    quote_base_regime TEXT NOT NULL DEFAULT '',
    quote_counter_regime TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_research_series_security ON research_series(security_id, kind);
CREATE TABLE research_observation (
    id TEXT PRIMARY KEY NOT NULL,
    series_id TEXT NOT NULL REFERENCES research_series(id),
    observed TEXT NOT NULL,
    released TEXT NOT NULL,
    value_text TEXT,
    scale INTEGER NOT NULL CHECK (scale > 0),
    source TEXT NOT NULL,
    verified INTEGER NOT NULL CHECK (verified IN (0,1)),
    revision INTEGER NOT NULL CHECK (revision > 0),
    supersedes_id TEXT UNIQUE REFERENCES research_observation(id),
    reason TEXT NOT NULL DEFAULT '',
    UNIQUE(series_id, observed, revision)
);
CREATE INDEX idx_research_observation_date ON research_observation(series_id, observed, released);
CREATE TABLE denomination_event (
    id TEXT PRIMARY KEY NOT NULL,
    currency TEXT NOT NULL,
    old_regime TEXT NOT NULL,
    new_regime TEXT NOT NULL,
    effective TEXT NOT NULL,
    new_per_old TEXT NOT NULL,
    source TEXT NOT NULL,
    UNIQUE(currency, old_regime, new_regime, effective)
);
CREATE TABLE research_screen (
    name TEXT PRIMARY KEY NOT NULL,
    filters_json TEXT NOT NULL
);
