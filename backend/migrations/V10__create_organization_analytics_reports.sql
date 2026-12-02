CREATE TABLE organization_analytics_reports (
    id BIGSERIAL PRIMARY KEY,
    organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    idempotency_key UUID,
    report_type TEXT NOT NULL CHECK (report_type IN ('project_summary', 'employee_activity')),
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    dispatched_at TIMESTAMPTZ,
    filters JSONB NOT NULL,
    result JSONB,
    failure_reason TEXT,
    UNIQUE (organization_id, idempotency_key)
);

CREATE INDEX organization_analytics_reports_history_idx
    ON organization_analytics_reports (organization_id, created_at DESC, id DESC);

-- The dispatcher scans only reports still waiting to be published.
CREATE INDEX organization_analytics_reports_dispatch_idx
    ON organization_analytics_reports (id) WHERE dispatched_at IS NULL;
