-- Phase 4: Local AI Forensic Investigation Engine schema

CREATE TABLE IF NOT EXISTS ai_runs (
    ai_run_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    question TEXT NOT NULL,
    retrieval_spec JSONB NOT NULL DEFAULT '{}'::jsonb,
    event_uids JSONB NOT NULL DEFAULT '[]'::jsonb,
    input_sha256 TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_digest TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    runtime TEXT NOT NULL,
    external BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL CHECK (status IN ('completed', 'abstained', 'rejected', 'error')),
    raw_output TEXT NOT NULL DEFAULT '',
    validator_report JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id TEXT PRIMARY KEY,
    ai_run_id TEXT NOT NULL REFERENCES ai_runs(ai_run_id),
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    finding_ref TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('observation', 'hypothesis', 'gap')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    supporting JSONB NOT NULL DEFAULT '[]'::jsonb,
    timestamps JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_artifact_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidence_strength TEXT NOT NULL CHECK (
        evidence_strength IN ('direct', 'corroborated', 'inference', 'insufficient')
    ),
    uncertainty TEXT NOT NULL DEFAULT '',
    missing_evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    analysis_method TEXT NOT NULL DEFAULT 'retrieval+llm',
    status TEXT NOT NULL DEFAULT 'proposed' CHECK (
        status IN ('proposed', 'verified', 'rejected')
    ),
    reviewed_by TEXT,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_findings_case ON findings (case_id, status);
