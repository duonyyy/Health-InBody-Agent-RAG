BEGIN;
DROP TABLE IF EXISTS auth_refresh_tokens;
DELETE FROM schema_migrations WHERE version = '20261125_05_auth_refresh_tokens';
COMMIT;
