CREATE TABLE projects (
    id BIGSERIAL PRIMARY KEY,
    organization_id BIGINT NOT NULL CONSTRAINT projects_organization_id_fkey
        REFERENCES organizations(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, organization_id)
);

CREATE INDEX projects_organization_id_idx ON projects (organization_id);

-- Project membership is distinct from organization membership.
CREATE TABLE project_members (
    project_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    organization_id BIGINT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, user_id),
    FOREIGN KEY (project_id, organization_id)
        REFERENCES projects (id, organization_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, organization_id)
        REFERENCES users (id, organization_id) ON DELETE CASCADE
);

CREATE INDEX project_members_user_id_idx ON project_members (user_id);

-- Keep the original creation response available for retries after edits or deletion.
CREATE TABLE project_create_requests (
    idempotency_key UUID PRIMARY KEY,
    project_id BIGINT NOT NULL,
    organization_id BIGINT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Helps cleanup jobs find expired idempotency keys in batches.
CREATE INDEX project_create_requests_created_at_idx
    ON project_create_requests (created_at);
