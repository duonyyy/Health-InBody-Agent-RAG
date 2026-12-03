# BodyWise Core API

Backend sở hữu API frontend, JWT/authz, consent, hồ sơ, measurements, OCR,
lịch sử hội thoại và PostgreSQL. Mọi thực thi graph, LLM, retrieval, rerank,
web search và ghi corpus đều gọi `agent-system` qua HTTP nội bộ.
Không còn mode chạy Agent local hoặc import graph trong Core/worker.

## Source và ranh giới

- `src/bodywise_core/api/`: validation, auth, rate limit và HTTP presentation.
- `src/bodywise_core/services/agent_gateway.py`: chat → Agent; chỉ truyền context/history do Core xác minh.
- `src/bodywise_core/services/runtime_gateway.py`: search, summarize, tools, corpus → Agent; không retry write.
- `src/bodywise_core/memory/`, `src/bodywise_core/persistence/`: dữ liệu đúng owner, consent, lịch sử, task bền vững.
- `src/bodywise_core/jobs/tasks.py`: Celery dispatch chat qua cùng gateway và retention PostgreSQL.
- `../shared/src/bodywise_shared/`: safety khẩn cấp, validation, wire schema, deadline và tiện ích I/O.

Các thư mục `agents`, `llm`, `rag`, `harness`, `health`, `integrations`, `pipelines`
đã chuyển khỏi `api-core/src/bodywise_core`. Image Core không cài LangGraph/Qdrant/OpenAI SDK.

Urgent chạy deterministic precheck trước DB, queue và Agent HTTP. Các phép tính sức khỏe
thông thường đi qua Agent. `/tools/safety` dùng cùng quy tắc safety thuần ở package shared.
Core không tự nạp BM25 và không tự kiểm Qdrant; `/health/ready` kiểm PostgreSQL,
schema refresh-token, Valkey và readiness có xác thực của Agent.

## Chạy

Tại repo root, làm theo [SETUP](../SETUP.md). `api-core/.env` là file tổng dùng cho
Compose interpolation; container Core chỉ nhận danh sách `environment` tường minh,
không nhận provider key. Cả hai dịch vụ cần cùng key từ `config/.env.health-agent`.

```powershell
python scripts/prepare_health_agent.py
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f api-core/docker-compose.yml config --quiet
```

Local Core dùng Python 3.10+:

```powershell
python -m pip install -e ./shared -e ./api-core
python -m uvicorn bodywise_core.api.app:app --host 127.0.0.1 --port 8000
```

Cấp DATABASE_URL, JWT/CORS và AGENT_SERVICE_URL/AGENT_SERVICE_KEY bằng cấu hình local.
Không cần cài package Agent để khởi động Core. Thiếu Agent thì urgent vẫn chạy;
chat thường trả degraded, các thao tác AI khác trả lỗi 5xx có chủ đích.
Không dùng development auth để vượt lỗi cấu hình production.

## Giới hạn

OCR vẫn phụ thuộc feature flag/dịch vụ OCR. Readiness không chứng minh LLM đã load.
Task processing sau worker crash chưa có cơ chế reconciliation hoàn chỉnh.
Các task Celery prototype `bot_rag_answer_message`/`bot_route_answer_message` đã bỏ;
khi cutover phải kiểm/drain task cũ, không replay mù các thao tác ghi corpus.

Xem [báo cáo tách hoàn chỉnh](../docs/reports/CORE_AGENT_INDEPENDENCE_2026-11-25.md)
để phân biệt source, test, Docker smoke cô lập và deployment thật.
