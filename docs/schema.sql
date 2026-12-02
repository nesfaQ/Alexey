PRAGMA foreign_keys = ON;
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    student_group TEXT NOT NULL
);
CREATE TABLE projects (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    UNIQUE(owner_id, name)
);
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    title TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE matrix_cells (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    stage TEXT NOT NULL CHECK(stage IN ('input', 'result')),
    row_index INTEGER NOT NULL CHECK(row_index >= 0),
    column_index INTEGER NOT NULL CHECK(column_index >= 0),
    value REAL NOT NULL,
    PRIMARY KEY(job_id, stage, row_index, column_index)
);
CREATE INDEX ix_jobs_project ON jobs(project_id, created_at);
