CREATE TABLE ingestion_imports (
    id BIGSERIAL PRIMARY KEY,
    idempotency_key UUID UNIQUE,
    request JSONB NOT NULL,
    organization_id BIGINT REFERENCES organizations(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    phase TEXT NOT NULL DEFAULT 'queued',
    counts JSONB NOT NULL,
    failure_reason TEXT,
    dispatched_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ingestion_imports_dispatch_idx ON ingestion_imports (id)
    WHERE dispatched_at IS NULL;

CREATE TABLE ingestion_source_links (
    organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    source_organization_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    local_id BIGINT NOT NULL,
    PRIMARY KEY (organization_id, provider, source_organization_id, kind, source_id)
);

ALTER TABLE issues
    ADD COLUMN assignee_id BIGINT,
    ADD CONSTRAINT issues_assignee_organization_id_fkey
        FOREIGN KEY (assignee_id, organization_id)
        REFERENCES users (id, organization_id) ON DELETE SET NULL (assignee_id);
