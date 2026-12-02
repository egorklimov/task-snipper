CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE issue_embeddings (
    issue_id BIGINT NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    text_revision BIGINT NOT NULL,
    embedding VECTOR NOT NULL,
    PRIMARY KEY (issue_id, model)
);

CREATE TABLE issue_embedding_jobs (
    id BIGSERIAL PRIMARY KEY,
    issue_id BIGINT NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    text_revision BIGINT NOT NULL,
    model TEXT NOT NULL,
    dispatched_at TIMESTAMPTZ,
    failed_at TIMESTAMPTZ,
    UNIQUE (issue_id, text_revision, model)
);

CREATE INDEX issue_embedding_jobs_dispatch_idx ON issue_embedding_jobs (id)
    WHERE dispatched_at IS NULL;
