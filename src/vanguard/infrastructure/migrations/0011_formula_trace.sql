CREATE TABLE formula_trace (
    digest TEXT PRIMARY KEY NOT NULL CHECK(length(digest)=64),
    metric TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE formula_trace_link (
    snapshot_kind TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    digest TEXT NOT NULL REFERENCES formula_trace(digest),
    PRIMARY KEY (snapshot_kind, snapshot_id, digest)
);
CREATE TRIGGER formula_trace_no_update BEFORE UPDATE ON formula_trace
BEGIN SELECT RAISE(ABORT, 'Immutable formula trace'); END;
CREATE TRIGGER formula_trace_no_delete BEFORE DELETE ON formula_trace
BEGIN SELECT RAISE(ABORT, 'Immutable formula trace'); END;
CREATE TRIGGER formula_trace_link_no_update BEFORE UPDATE ON formula_trace_link
BEGIN SELECT RAISE(ABORT, 'Immutable formula trace link'); END;
CREATE TRIGGER formula_trace_link_no_delete BEFORE DELETE ON formula_trace_link
BEGIN SELECT RAISE(ABORT, 'Immutable formula trace link'); END;
