CREATE TABLE opportunity_comparison (
    id TEXT PRIMARY KEY NOT NULL,
    workspace_kind TEXT NOT NULL CHECK(workspace_kind IN ('demo','real')),
    title TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE opportunity_revision (
    id TEXT PRIMARY KEY NOT NULL,
    comparison_id TEXT NOT NULL REFERENCES opportunity_comparison(id),
    revision_no INTEGER NOT NULL CHECK(revision_no>0),
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    input_json TEXT NOT NULL,
    input_sha256 TEXT NOT NULL CHECK(length(input_sha256)=64),
    evidence_json TEXT NOT NULL,
    evidence_sha256 TEXT NOT NULL CHECK(length(evidence_sha256)=64),
    UNIQUE(comparison_id,revision_no)
);
CREATE TABLE opportunity_snapshot (
    id TEXT PRIMARY KEY NOT NULL REFERENCES opportunity_revision(id),
    result_json TEXT NOT NULL,
    result_sha256 TEXT NOT NULL CHECK(length(result_sha256)=64),
    trace_digests_json TEXT NOT NULL
);
CREATE TABLE opportunity_artifact (
    snapshot_id TEXT NOT NULL REFERENCES opportunity_snapshot(id),
    kind TEXT NOT NULL CHECK(kind IN ('pdf','csv','json')),
    body BLOB NOT NULL CHECK(length(body)<=25000000),
    sha256 TEXT NOT NULL CHECK(length(sha256)=64),
    PRIMARY KEY(snapshot_id,kind)
);
CREATE TRIGGER opportunity_header_no_update BEFORE UPDATE ON opportunity_comparison
BEGIN SELECT RAISE(ABORT,'Immutable opportunity comparison'); END;
CREATE TRIGGER opportunity_header_no_delete BEFORE DELETE ON opportunity_comparison
BEGIN SELECT RAISE(ABORT,'Immutable opportunity comparison'); END;
CREATE TRIGGER opportunity_revision_no_update BEFORE UPDATE ON opportunity_revision
BEGIN SELECT RAISE(ABORT,'Immutable opportunity revision'); END;
CREATE TRIGGER opportunity_revision_no_delete BEFORE DELETE ON opportunity_revision
BEGIN SELECT RAISE(ABORT,'Immutable opportunity revision'); END;
CREATE TRIGGER opportunity_snapshot_no_update BEFORE UPDATE ON opportunity_snapshot
BEGIN SELECT RAISE(ABORT,'Immutable opportunity snapshot'); END;
CREATE TRIGGER opportunity_snapshot_no_delete BEFORE DELETE ON opportunity_snapshot
BEGIN SELECT RAISE(ABORT,'Immutable opportunity snapshot'); END;
CREATE TRIGGER opportunity_artifact_no_update BEFORE UPDATE ON opportunity_artifact
BEGIN SELECT RAISE(ABORT,'Immutable opportunity artifact'); END;
CREATE TRIGGER opportunity_artifact_no_delete BEFORE DELETE ON opportunity_artifact
BEGIN SELECT RAISE(ABORT,'Immutable opportunity artifact'); END;
