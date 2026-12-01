-- DESIGN ONLY. Validate in an in-memory database; never run against live data.
-- Existing users(id), projects(id), scans(id) are prerequisites.
-- Set foreign_keys and busy_timeout on EVERY application connection.
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;

CREATE TABLE editor_schema_migrations (
  version INTEGER PRIMARY KEY,
  checksum TEXT NOT NULL,
  applied_at TEXT NOT NULL
);

CREATE TABLE editor_workspaces (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL UNIQUE REFERENCES projects(id) ON DELETE RESTRICT,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 80),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT
);
CREATE INDEX editor_workspaces_owner ON editor_workspaces(owner_id,deleted_at,updated_at);

CREATE TABLE editor_documents (
  workspace_id TEXT PRIMARY KEY REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  schema_version INTEGER NOT NULL CHECK(schema_version=1),
  revision INTEGER NOT NULL CHECK(revision>=1),
  body_json TEXT NOT NULL CHECK(json_valid(body_json)),
  sha256 TEXT NOT NULL CHECK(length(sha256)=64),
  updated_at TEXT NOT NULL
);

CREATE TABLE editor_revisions (
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  revision INTEGER NOT NULL CHECK(revision>=1),
  kind TEXT NOT NULL CHECK(kind IN ('initial','autosave','milestone','import','restore')),
  schema_version INTEGER NOT NULL CHECK(schema_version=1),
  body_json TEXT NOT NULL CHECK(json_valid(body_json)),
  sha256 TEXT NOT NULL CHECK(length(sha256)=64),
  label TEXT CHECK(label IS NULL OR length(label)<=120),
  created_at TEXT NOT NULL,
  PRIMARY KEY(workspace_id,revision)
);

CREATE TABLE editor_assets (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  display_name TEXT NOT NULL,
  logical_path TEXT NOT NULL,
  storage_key TEXT NOT NULL UNIQUE,
  mime TEXT NOT NULL CHECK(mime IN ('image/png','image/jpeg','image/webp','text/css')),
  size_bytes INTEGER NOT NULL CHECK(size_bytes>0 AND size_bytes<=10485760),
  sha256 TEXT NOT NULL CHECK(length(sha256)=64),
  source_kind TEXT NOT NULL CHECK(source_kind IN ('upload','capture','generated')),
  created_at TEXT NOT NULL,
  gc_marked_at TEXT,
  UNIQUE(workspace_id,logical_path)
);
CREATE INDEX editor_assets_workspace ON editor_assets(workspace_id,sha256);

CREATE TABLE editor_targets (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  label TEXT NOT NULL CHECK(length(label) BETWEEN 1 AND 80),
  origin TEXT NOT NULL,
  purpose TEXT NOT NULL CHECK(purpose IN ('import','api','both')),
  allowed_methods_json TEXT NOT NULL CHECK(json_valid(allowed_methods_json)),
  allowed_paths_json TEXT NOT NULL CHECK(json_valid(allowed_paths_json)),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(workspace_id,origin)
);

CREATE TABLE editor_import_jobs (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  source_kind TEXT NOT NULL CHECK(source_kind IN ('html','url')),
  target_id TEXT REFERENCES editor_targets(id) ON DELETE RESTRICT,
  base_revision INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('queued','running','awaiting_apply','completed','partial','failed','cancelled')),
  stage TEXT,
  idempotency_key TEXT NOT NULL CHECK(length(idempotency_key) BETWEEN 1 AND 128),
  request_sha256 TEXT NOT NULL CHECK(length(request_sha256)=64),
  result_json TEXT CHECK(result_json IS NULL OR json_valid(result_json)),
  warnings_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(warnings_json)),
  error_code TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(workspace_id,idempotency_key),
  FOREIGN KEY(workspace_id,base_revision) REFERENCES editor_revisions(workspace_id,revision) ON DELETE RESTRICT
);
CREATE INDEX editor_import_jobs_queue ON editor_import_jobs(status,created_at);

CREATE TABLE editor_exports (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  revision INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('queued','running','completed','failed','cancelled')),
  idempotency_key TEXT NOT NULL,
  request_sha256 TEXT NOT NULL,
  storage_key TEXT UNIQUE,
  size_bytes INTEGER CHECK(size_bytes IS NULL OR size_bytes>=0),
  error_code TEXT,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  UNIQUE(workspace_id,idempotency_key),
  FOREIGN KEY(workspace_id,revision) REFERENCES editor_revisions(workspace_id,revision) ON DELETE RESTRICT
);

CREATE TABLE editor_action_runs (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES editor_workspaces(id) ON DELETE RESTRICT,
  revision INTEGER NOT NULL,
  action_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_sha256 TEXT NOT NULL,
  method TEXT NOT NULL CHECK(method IN ('GET','POST','PUT','PATCH','DELETE')),
  status TEXT NOT NULL CHECK(status IN ('pending','running','completed','failed','unknown')),
  response_status INTEGER,
  elapsed_ms INTEGER CHECK(elapsed_ms IS NULL OR elapsed_ms>=0),
  error_code TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(workspace_id,idempotency_key),
  FOREIGN KEY(workspace_id,revision) REFERENCES editor_revisions(workspace_id,revision) ON DELETE RESTRICT
);

CREATE TABLE editor_review_links (
  workspace_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  scan_id TEXT NOT NULL UNIQUE REFERENCES scans(id) ON DELETE RESTRICT,
  created_at TEXT NOT NULL,
  PRIMARY KEY(workspace_id,revision,scan_id),
  FOREIGN KEY(workspace_id,revision) REFERENCES editor_revisions(workspace_id,revision) ON DELETE RESTRICT
);

-- No triggers duplicate document JSON into mutable page/component tables.
-- Enforce same-workspace target references and JSON IDs in the service layer.
-- Unknown API execution after process termination MUST NOT be replayed.
-- Revision retention also preserves import/action/export/review references.
