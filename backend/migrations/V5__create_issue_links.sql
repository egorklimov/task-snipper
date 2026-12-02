CREATE TABLE project_issue_link_types (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (project_id, name),
    UNIQUE (id, project_id)
);

CREATE TABLE issue_links (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_issue_id BIGINT NOT NULL,
    target_issue_id BIGINT NOT NULL,
    link_type_id BIGINT NOT NULL,
    comment TEXT NOT NULL,
    created_by BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (source_issue_id <> target_issue_id),
    FOREIGN KEY (source_issue_id, project_id)
        REFERENCES issues (id, project_id) ON DELETE CASCADE,
    FOREIGN KEY (target_issue_id, project_id)
        REFERENCES issues (id, project_id) ON DELETE CASCADE,
    FOREIGN KEY (link_type_id, project_id)
        REFERENCES project_issue_link_types (id, project_id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX issue_links_source_issue_id_idx ON issue_links (source_issue_id);
CREATE INDEX issue_links_target_issue_id_idx ON issue_links (target_issue_id);
