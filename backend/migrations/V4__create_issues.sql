CREATE TABLE issues (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    organization_id BIGINT NOT NULL,
    short_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    created_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (project_id, short_id),
    UNIQUE (id, project_id),
    UNIQUE (id, project_id, organization_id),
    FOREIGN KEY (project_id, organization_id)
        REFERENCES projects (id, organization_id) ON DELETE CASCADE,
    FOREIGN KEY (created_by, organization_id)
        REFERENCES users (id, organization_id) ON DELETE SET NULL
);

CREATE INDEX issues_project_title_idx ON issues (project_id, title);

-- Prevent duplicate issues by the same creator within a project.
CREATE UNIQUE INDEX issues_creator_title_description_uidx
    ON issues (project_id, created_by, title, description)
    WHERE created_by IS NOT NULL;
