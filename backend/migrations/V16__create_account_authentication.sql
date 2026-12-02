CREATE TABLE auth_accounts (
    id BIGSERIAL PRIMARY KEY,
    password_hash TEXT,
    disabled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Keep tenant user IDs stable for issues, comments, and imported history.
ALTER TABLE users
    ADD COLUMN account_id BIGINT REFERENCES auth_accounts(id),
    ADD COLUMN access_revoked_at TIMESTAMPTZ;

CREATE UNIQUE INDEX users_account_organization_uidx
    ON users (account_id, organization_id)
    WHERE account_id IS NOT NULL;

CREATE TABLE auth_account_emails (
    id BIGSERIAL PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES auth_accounts(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    verified_at TIMESTAMPTZ,
    retired_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX auth_account_emails_account_id_idx ON auth_account_emails (account_id);

-- Only an active, verified address can identify an account for password sign-in.
CREATE UNIQUE INDEX auth_account_emails_verified_active_uidx
    ON auth_account_emails (lower(btrim(email)))
    WHERE verified_at IS NOT NULL AND retired_at IS NULL;

-- OIDC identities are stable within an issuer even when an email address changes.
CREATE TABLE auth_identities (
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    account_id BIGINT NOT NULL REFERENCES auth_accounts(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (issuer, subject)
);

CREATE INDEX auth_identities_account_id_idx ON auth_identities (account_id);

CREATE TABLE auth_sessions (
    token_hash BYTEA PRIMARY KEY CHECK (octet_length(token_hash) = 32),
    account_id BIGINT NOT NULL REFERENCES auth_accounts(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL CHECK (expires_at > created_at),
    revoked_at TIMESTAMPTZ
);

CREATE INDEX auth_sessions_account_id_idx ON auth_sessions (account_id);
CREATE INDEX auth_sessions_expires_at_idx ON auth_sessions (expires_at);

CREATE TABLE organization_invitations (
    id BIGSERIAL PRIMARY KEY,
    organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member',
    invited_by_user_id BIGINT,
    target_user_id BIGINT,
    token_hash BYTEA NOT NULL UNIQUE CHECK (octet_length(token_hash) = 32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL CHECK (expires_at > created_at),
    accepted_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    CHECK (accepted_at IS NULL OR revoked_at IS NULL),
    FOREIGN KEY (invited_by_user_id, organization_id)
        REFERENCES users (id, organization_id) ON DELETE SET NULL (invited_by_user_id),
    FOREIGN KEY (target_user_id, organization_id)
        REFERENCES users (id, organization_id) ON DELETE CASCADE
);

CREATE INDEX organization_invitations_organization_email_idx
    ON organization_invitations (organization_id, lower(btrim(email)));

CREATE INDEX organization_invitations_expires_at_idx
    ON organization_invitations (expires_at);


-- Keep the initiating account available while a new destination is still being prepared.
ALTER TABLE ingestion_imports ADD COLUMN requested_by_account_id BIGINT REFERENCES auth_accounts(id);

ALTER TABLE organization_analytics_reports
    ADD COLUMN requested_by_account_id BIGINT REFERENCES auth_accounts(id);
