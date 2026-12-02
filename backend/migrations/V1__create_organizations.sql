CREATE TABLE organizations (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Keep the original creation response available for retries after edits or deletion.
CREATE TABLE organization_create_requests (
    idempotency_key UUID PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Helps cleanup jobs find expired idempotency keys in batches without scanning the table.
CREATE INDEX organization_create_requests_created_at_idx
    ON organization_create_requests (created_at);
