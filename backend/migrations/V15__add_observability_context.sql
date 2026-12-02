ALTER TABLE assistant_sessions ADD COLUMN trace_context JSONB NOT NULL DEFAULT '{}';
ALTER TABLE assistant_turns ADD COLUMN trace_context JSONB NOT NULL DEFAULT '{}';
ALTER TABLE issue_embedding_jobs ADD COLUMN trace_context JSONB NOT NULL DEFAULT '{}';
ALTER TABLE organization_analytics_reports ADD COLUMN trace_context JSONB NOT NULL DEFAULT '{}';

-- Support the rolling active-user windows without scanning older turns.
CREATE INDEX assistant_turns_activity_idx ON assistant_turns (created_at) INCLUDE (user_id);
