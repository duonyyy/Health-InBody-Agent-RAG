FROM python:3.10-slim-bookworm
WORKDIR /usr/src/app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY shared/ /opt/bodywise-shared/
RUN pip install --no-cache-dir /opt/bodywise-shared
COPY api-core/requirements.txt api-core/pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt
COPY api-core/src/ ./src/
RUN pip install --no-cache-dir --no-deps .
COPY api-core/entrypoint.sh ./entrypoint.sh
RUN chmod +x ./entrypoint.sh
ENTRYPOINT ["/usr/src/app/entrypoint.sh"]
CMD ["uvicorn", "bodywise_core.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
