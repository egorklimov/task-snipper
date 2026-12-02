ALTER TABLE projects ADD COLUMN allowed_tags TEXT[] NOT NULL DEFAULT '{}';
ALTER TABLE project_create_requests ADD COLUMN allowed_tags TEXT[] NOT NULL DEFAULT '{}';

ALTER TABLE issues
    ADD COLUMN manual_tags TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN automatic_tags TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN text_revision BIGINT NOT NULL DEFAULT 1;

CREATE TABLE issue_tagging_jobs (
    id BIGSERIAL PRIMARY KEY,
    issue_id BIGINT NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    text_revision BIGINT NOT NULL,
    dispatched_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    UNIQUE (issue_id, text_revision)
);

CREATE INDEX issue_tagging_jobs_dispatch_idx ON issue_tagging_jobs (id)
    WHERE dispatched_at IS NULL;
