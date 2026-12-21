-- Level 09: versioned research and isolated learning review
CREATE TABLE thesis (
    id TEXT PRIMARY KEY NOT NULL,
    workspace_kind TEXT NOT NULL CHECK(workspace_kind IN ('demo','real')),
    kind TEXT NOT NULL CHECK(kind IN ('equity','bank','credit','portfolio','macro')),
    subject_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE thesis_version (
    id TEXT PRIMARY KEY NOT NULL,
    thesis_id TEXT NOT NULL REFERENCES thesis(id),
    version_no INTEGER NOT NULL,
    coverage_date TEXT NOT NULL,
    review_date TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Draft','Ready','Qualified')),
    body_json TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(thesis_id,version_no)
);
CREATE TABLE thesis_artifact (
    version_id TEXT NOT NULL REFERENCES thesis_version(id),
    kind TEXT NOT NULL CHECK(kind IN ('pdf','csv','json')),
    body BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    PRIMARY KEY(version_id,kind)
);
CREATE INDEX idx_thesis_subject ON thesis(kind,subject_id);
CREATE INDEX idx_thesis_review ON thesis_version(review_date);
CREATE TABLE academy_attempt (
    id TEXT PRIMARY KEY NOT NULL,
    lesson_id TEXT NOT NULL,
    content_version TEXT NOT NULL,
    attempted_at TEXT NOT NULL,
    correct INTEGER NOT NULL CHECK(correct IN (0,1)),
    answer TEXT NOT NULL
);
CREATE INDEX idx_academy_attempt_lesson ON academy_attempt(lesson_id,attempted_at);
CREATE TABLE academy_review (
    lesson_id TEXT PRIMARY KEY NOT NULL,
    content_version TEXT NOT NULL,
    confidence INTEGER NOT NULL CHECK(confidence BETWEEN 0 AND 5),
    notes TEXT NOT NULL DEFAULT '',
    review_date TEXT NOT NULL DEFAULT ''
);
