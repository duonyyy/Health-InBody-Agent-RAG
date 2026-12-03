FROM python:3.11-slim-bookworm
WORKDIR /usr/src/app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY shared/ /opt/bodywise-shared/
RUN pip install --no-cache-dir /opt/bodywise-shared
COPY agent-system/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY agent-system/pyproject.toml agent-system/README.md ./
COPY agent-system/src/ ./src/
RUN pip install --no-cache-dir --no-deps . && useradd --uid 10001 --create-home agent \
    && mkdir -p /var/lib/bodywise/corpus_locks && chown agent:agent /var/lib/bodywise/corpus_locks
USER agent
ENV HEALTH_AGENT_DATA_DIR=/data CORPUS_LOCK_DIR=/var/lib/bodywise/corpus_locks
CMD ["bodywise-agent", "--host", "0.0.0.0", "--port", "8100"]
