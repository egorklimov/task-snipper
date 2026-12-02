CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);

-- Supports scanning recorded events by time and applying retention in batches.
CREATE INDEX outbox_events_occurred_at_event_id_idx
    ON outbox_events (occurred_at, event_id);
