# BodyWise Health/InBody Agent

`agent-system` là dịch vụ thực thi agent của hệ thống Health/InBody. Entry point mặc
định `bodywise_agent.app:app` chạy domain `health_inbody`, cổng 8100. CLI là
`bodywise-agent` hoặc `python -m bodywise_agent`. Cấu hình miền khác bị từ chối, không tự rơi về bán lẻ.

Frontend → Core API (`api-core`, cổng 8000) → Health Agent → tools / LLM / RAG.

Core sở hữu JWT, user, consent, measurements, OCR, lịch sử và PostgreSQL. Core nạp
snapshot theo owner rồi gọi `POST /internal/v1/answer` bằng service key riêng.
Agent không kết nối CSDL nghiệp vụ; response giữ contract hiện tại để frontend tiếp
tục dùng `/agent/answer`. Urgent được kiểm tra trước DB/remote tại Core và trước
hàng đợi xử lý ở Agent.

## Cấu trúc đang dùng

```text
src/bodywise_agent/             # HTTP adapter, bootstrap, CLI
src/bodywise_agent/agents/       # Graph, specialist, safety, composer
src/bodywise_agent/harness/      # Injection, citation, critic, retry, budget policy
src/bodywise_agent/llm/, rag/    # Provider, retrieval, corpus lifecycle
src/bodywise_agent/health/, integrations/ # Tools và web search
src/bodywise_agent/pipelines/    # CLI import staging
evals/                         # Benchmark và golden set hiện có
requirements.txt               # Nguồn dependency duy nhất
docker-compose.yml             # Agent nội bộ, không publish cổng host
Dockerfile              # Image riêng, không copy auth/persistence/jobs
tests/unit/, tests/integration/ # Test Agent, không cần Core
```

Toàn bộ runtime AI nằm trong `agent-system/src`; không import hoặc copy `api-core/src`.
Package `bodywise-shared` chỉ chứa safety/validation, wire contract, budget/history,
trust admission và tiện ích I/O dùng cho cả hai dịch vụ. Wheel Agent chứa graph,
harness, LLM, RAG, tools và pipeline. Core không chạy graph local.

## Docker — từ thư mục gốc dự án

```powershell
python scripts/prepare_health_agent.py
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f agent-system/docker-compose.yml config --quiet
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f api-core/docker-compose.yml config --quiet
```

Sau khi kiểm tra job import, collection/count/alias và manifest theo [AGENTS](../AGENTS.md),
khởi động Agent trước rồi Core theo [SETUP](../SETUP.md). Không restart dịch vụ đang
import. Không xóa collection/volume. Cùng file key được cấp cho cả hai dịch vụ.

## Local — từ thư mục gốc dự án

Dùng Python 3.11 và môi trường riêng:

```powershell
py -3.11 -m venv agent-system/.venv-health
agent-system/.venv-health/Scripts/python -m pip install -e ./shared -e './agent-system[dev]'
```

Tạo file `config/.env.health-agent.local` từ `agent-system/.env.example`, đặt endpoint
host thực tế và provider/model của bạn. Script tạo key không ghi đè key hiện có:

```powershell
python scripts/prepare_health_agent.py
agent-system/.venv-health/Scripts/bodywise-agent --env-file config/.env.health-agent.local --env-file config/.env.health-agent
```

CLI chỉ nạp các file được chỉ định, theo thứ tự; không tự nạp `.env` có sẵn.
File key đặt cuối để override trường key trống trong template. Agent bind loopback
127.0.0.1:8100. Core chạy host phải được cấp cùng key
và `AGENT_SERVICE_URL=http://127.0.0.1:8100`. Core chỉ thực thi Agent qua HTTP;
`AGENT_EXECUTION_MODE` cũ không còn chọn đường chạy local.

Cài `bodywise-shared` cùng Agent khi dùng wheel hoặc editable; không cần source backend.
Triển khai dùng Dockerfile. `LLM_PROVIDER=none` chỉ chạy deterministic/degraded,
không chứng minh provider hoạt động.

## Kiểm chứng

```powershell
python -m pytest agent-system/tests -q -p no:cacheprovider
```

`/health` chỉ liveness; `/internal/v1/ready` có service auth, kiểm corpus/release,
chưa chứng minh LLM đã load. Chi tiết contract và giới hạn ở [báo cáo ranh giới](../docs/reports/CORE_AGENT_INDEPENDENCE_2026-11-25.md).

Source nền tảng cũ, domain/corpus bán lẻ, cấu hình, scripts, eval và test đi kèm đã
được loại bỏ vì không tham gia đường chạy Health. Package chỉ giữ adapter Health,
graph ba specialist và các dependency đang dùng. Alias `main.py`/`health_app.py` đã bỏ sau khi chuyển caller sang package;
lớp import graph ở Core đã bỏ. PostgreSQL memory, RAG và health safety đang dùng không bị xóa.

Chi tiết harness đã đọc, thay đổi và bằng chứng: [báo cáo tách hoàn chỉnh](../docs/reports/CORE_AGENT_INDEPENDENCE_2026-11-25.md).
