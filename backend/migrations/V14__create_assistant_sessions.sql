CREATE TABLE assistant_sessions (
    id UUID PRIMARY KEY,
    organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id BIGINT NOT NULL,
    project_id BIGINT,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (user_id, organization_id) REFERENCES users (id, organization_id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, organization_id) REFERENCES projects (id, organization_id)
        ON DELETE SET NULL (project_id)
);

CREATE INDEX assistant_sessions_actor_updated_idx
    ON assistant_sessions (organization_id, user_id, updated_at DESC, id);

CREATE TABLE assistant_turns (
    id BIGSERIAL PRIMARY KEY,
    turn_id UUID NOT NULL UNIQUE,
    session_id UUID NOT NULL REFERENCES assistant_sessions(id) ON DELETE CASCADE,
    organization_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    idempotency_key UUID NOT NULL,
    request JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    stage TEXT,
    reply TEXT NOT NULL DEFAULT '',
    issues JSONB NOT NULL DEFAULT '[]',
    blocks JSONB NOT NULL DEFAULT '[]',
    pending_issue JSONB,
    failure_reason TEXT,
    last_event_id BIGINT NOT NULL DEFAULT 0,
    replay_floor BIGINT NOT NULL DEFAULT 0,
    claim_token UUID,
    claim_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (organization_id, user_id, idempotency_key)
);

CREATE INDEX assistant_turns_session_idx ON assistant_turns (session_id, id);
CREATE INDEX assistant_turns_pending_idx ON assistant_turns (id)
    WHERE status IN ('queued', 'running');
CREATE UNIQUE INDEX assistant_turns_one_active_idx ON assistant_turns (session_id)
    WHERE status IN ('queued', 'running');

CREATE TABLE assistant_turn_events (
    turn_id BIGINT NOT NULL REFERENCES assistant_turns(id) ON DELETE CASCADE,
    sequence BIGINT NOT NULL,
    name TEXT NOT NULL,
    data JSONB NOT NULL,
    PRIMARY KEY (turn_id, sequence)
);
