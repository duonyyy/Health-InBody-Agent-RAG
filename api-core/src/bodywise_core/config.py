"""Core database and queue configuration."""
import os

DEFAULT_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://health_user:change-me@localhost:5432/health_inbody",
)

_redis_host = os.getenv("REDIS_HOST", "valkey-db")
_redis_port = os.getenv("REDIS_PORT", "6379")
_redis_db = os.getenv("REDIS_DB", "0")
_redis_password = os.getenv("REDIS_PASSWORD", "").strip()

if _redis_password:
    _default_broker = f"redis://:{_redis_password}@{_redis_host}:{_redis_port}/{_redis_db}"
else:
    _default_broker = f"redis://{_redis_host}:{_redis_port}/{_redis_db}"

DEFAULT_CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", _default_broker)
DEFAULT_CELERY_RESULT_BACKEND = os.getenv(
    "CELERY_RESULT_BACKEND",
    DEFAULT_CELERY_BROKER_URL,
)


# Core gateway and queue deadlines; Agent policy is owned by Agent.
AGENT_MAX_REQUEST_TIMEOUT_SECONDS = max(
    5.0,
    min(55.0, float(os.getenv("AGENT_MAX_REQUEST_TIMEOUT_SECONDS", "55"))),
)
AGENT_REQUEST_TIMEOUT_SECONDS = min(
    AGENT_MAX_REQUEST_TIMEOUT_SECONDS,
    max(1.0, float(os.getenv("AGENT_REQUEST_TIMEOUT_SECONDS", "50"))),
)
