BEGIN;
CREATE TABLE IF NOT EXISTS auth_refresh_tokens (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_auth_refresh_tokens_user_id ON auth_refresh_tokens(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS ix_auth_refresh_tokens_token_hash ON auth_refresh_tokens(token_hash);
INSERT INTO schema_migrations(version) VALUES ('20261125_05_auth_refresh_tokens') ON CONFLICT DO NOTHING;
COMMIT;
