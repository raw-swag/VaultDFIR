-- Phase 3: Forensic Parsing & Timeline Engine schema
-- Derived data stored separately from immutable originals.

CREATE TABLE IF NOT EXISTS parse_runs (
    parse_run_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    artifact_id TEXT NOT NULL REFERENCES artifacts(artifact_id),
    parser_id TEXT NOT NULL,
    parser_version TEXT NOT NULL,
    upstream_version TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'partial', 'failed', 'unsupported')),
    record_count INTEGER NOT NULL DEFAULT 0,
    event_count INTEGER NOT NULL DEFAULT 0,
    diagnostic_count INTEGER NOT NULL DEFAULT 0,
    record_tree_root TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS events (
    event_uid TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    artifact_id TEXT NOT NULL REFERENCES artifacts(artifact_id),
    parse_run_id TEXT NOT NULL REFERENCES parse_runs(parse_run_id),
    ts_utc TIMESTAMPTZ NOT NULL,
    ts_ns BIGINT NOT NULL,
    ts_raw TEXT NOT NULL,
    ts_source TEXT NOT NULL,
    host TEXT NOT NULL DEFAULT '',
    channel TEXT NOT NULL DEFAULT '',
    provider TEXT NOT NULL DEFAULT '',
    event_code INTEGER NOT NULL DEFAULT 0,
    record_id BIGINT NOT NULL DEFAULT 0,
    record_index INTEGER NOT NULL DEFAULT 0,
    severity TEXT NOT NULL DEFAULT 'info',
    user_name TEXT,
    user_sid TEXT,
    logon_id TEXT,
    process_guid TEXT,
    process_id INTEGER,
    process_image TEXT,
    parent_process_guid TEXT,
    parent_image TEXT,
    command_line TEXT,
    file_path TEXT,
    registry_key TEXT,
    hashes JSONB NOT NULL DEFAULT '{}'::jsonb,
    src_ip TEXT,
    src_port INTEGER,
    dst_ip TEXT,
    dst_port INTEGER,
    protocol TEXT,
    fields JSONB NOT NULL DEFAULT '{}'::jsonb,
    raw_record_sha256 TEXT NOT NULL,
    fts_doc TSVECTOR GENERATED ALWAYS AS (
        to_tsvector(
            'english',
            coalesce(command_line, '') || ' ' ||
            coalesce(process_image, '') || ' ' ||
            coalesce(file_path, '') || ' ' ||
            coalesce(registry_key, '') || ' ' ||
            coalesce(user_name, '') || ' ' ||
            coalesce(host, '') || ' ' ||
            coalesce(fields::text, '')
        )
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_events_case_keyset ON events (case_id, ts_ns, event_uid);
CREATE INDEX IF NOT EXISTS idx_events_case_code ON events (case_id, event_code);
CREATE INDEX IF NOT EXISTS idx_events_case_host ON events (case_id, host);
CREATE INDEX IF NOT EXISTS idx_events_fts ON events USING GIN (fts_doc);

CREATE TABLE IF NOT EXISTS parse_diagnostics (
    diagnostic_id TEXT PRIMARY KEY,
    parse_run_id TEXT NOT NULL REFERENCES parse_runs(parse_run_id),
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    artifact_id TEXT NOT NULL REFERENCES artifacts(artifact_id),
    code TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('info', 'warning', 'error')),
    message TEXT NOT NULL,
    record_id BIGINT,
    record_index INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS event_links (
    link_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    src_event_uid TEXT NOT NULL REFERENCES events(event_uid),
    dst_event_uid TEXT NOT NULL REFERENCES events(event_uid),
    link_type TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('deterministic', 'heuristic', 'detection')),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_event_links_case_src ON event_links (case_id, src_event_uid);
CREATE INDEX IF NOT EXISTS idx_event_links_case_dst ON event_links (case_id, dst_event_uid);
