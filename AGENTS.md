# AGENTS.md

Hướng dẫn làm việc cho coding agent trong dự án Health/InBody Agent RAG.

## 1. Mục tiêu dự án

Dự án cung cấp trợ lý tiếng Việt về:

- chỉ số InBody như BMI, PBF, SMM, BFM và mỡ nội tạng;
- dinh dưỡng và lịch tập ở mức tham khảo;
- RAG trên corpus sức khỏe/InBody;
- cảnh báo an toàn y tế, không chẩn đoán và không kê đơn.

Hệ thống hiện là MVP đang được nâng lên Agent RAG beta. Không được mô tả hệ thống là production-ready nếu chưa qua các quality gate trong `docs/implementation-roadmap/README.md`.

## 2. Giao tiếp và tư duy

- Trao đổi với người dùng bằng tiếng Việt, ngắn gọn và thẳng thắn.
- Chủ động chỉ ra giả định sai, dữ liệu thiếu, thiên kiến corpus và rủi ro an toàn.
- Không biến kết quả smoke test nhỏ thành tuyên bố accuracy tổng quát.
- Phân biệt rõ:
  - source đã sửa;
  - test trong process;
  - container đã restart;
  - runtime thật đã nhận code mới.
- Khi công việc kéo dài, cập nhật tiến độ theo từng đợt và nêu blocker thật.

## 3. Kiến trúc chính

| Thành phần | Vị trí | Vai trò |
|---|---|---|
| Core API | `api-core/src/bodywise_core/` | FastAPI, auth/owner/consent, PostgreSQL, chat history và Celery |
| Agent | `agent-system/src/bodywise_agent/` | HTTP nội bộ, graph, specialist và harness |
| Agent graph | `agent-system/src/bodywise_agent/agents/graph.py` | Routing và orchestration |
| LLM adapter | `agent-system/src/bodywise_agent/llm/client.py` | Provider và model từ env |
| Retrieval | `agent-system/src/bodywise_agent/rag/` | Dense/BM25, provenance, corpus lifecycle |
| Import | `agent-system/src/bodywise_agent/pipelines/import_data.py` | CLI import staging, input tường minh |
| Shared | `shared/src/bodywise_shared/` | Contracts, safety thuần và bounded runtime primitives |
| Pipeline | `data-pipeline/src/data_pipeline/` | Xử lý dữ liệu offline; không chạy trong Core |
| Frontend | `frontend/` | Next.js gọi Core API |
| Database | `infra/database/`, `api-core/src/bodywise_core/persistence/` | PostgreSQL/migrations và persistence |
| Hạ tầng | `infra/` | PostgreSQL, Qdrant, Valkey và embedding service |
| OCR | `ocr-paddle-services/` | Dịch vụ OCR độc lập, qua Core gateway |

Các tài liệu bắt buộc đọc trước thay đổi lớn:

1. `docs/implementation-roadmap/README.md`
2. `docs/implementation-roadmap/00-p0-trust-rag-safety.md`
3. `docs/implementation-roadmap/01-p1-progress-and-personalization.md`
4. `SETUP.md`
5. README của component đang sửa.

## 4. Quy tắc không được vi phạm

### 4.1 Model-agnostic

- Không hard-code tên model trong `agent-system/src/bodywise_agent`.
- Provider, model và capability phải lấy từ biến môi trường.
- Các biến hiện dùng:
  - `LLM_PROVIDER`;
  - `OLLAMA_MODEL`;
  - `OPENAI_MODEL`;
  - `OLLAMA_THINK=auto|true|false`;
  - task token/timeout variables.
- `auto` phải bỏ field model-specific khỏi request thay vì đoán model hỗ trợ.
- Không viết điều kiện kiểu `if model == "qwen..."`.
- Khi đổi model, API contract và Agent graph không được buộc phải đổi.

### 4.2 Safety trước LLM/RAG

- Deterministic safety pre-check luôn chạy trước route, query rewrite và retrieval.
- `urgent` phải trả fast-path; không gọi LLM, Qdrant, reranker hoặc web search.
- Không chẩn đoán, kê đơn hoặc cam kết kết quả y khoa.
- Không để câu trả lời do LLM sinh làm mất cảnh báo từ safety tool.
- Mọi thay đổi safety phải có regression test.

### 4.3 Dữ liệu sức khỏe

- Không log PII/chỉ số sức khỏe đầy đủ nếu không cần.
- Không tin `user_id` do client gửi trong môi trường production; phải lấy từ auth context.
- Không làm lộ dữ liệu giữa hai user.
- Không đưa secret, password hoặc API key vào Git, report hay log.

### 4.4 Qdrant và import

- Không restart embedding/backend khi bulk import đang chạy nếu chưa kiểm tra và chủ động chấp nhận dừng job.
- Trước mọi restart, ghi lại:
  - point count;
  - import process/job status;
  - collection status;
  - manifest hoặc log cuối.
- Không xóa/ghi đè collection đang phục vụ.
- Migration phải dùng collection version mới và alias blue/green.
- Import phải idempotent, dùng stable ID/content hash và có manifest.
- `green` chỉ chứng minh collection hoạt động, không chứng minh import đầy đủ.
- Không so sánh retrieval benchmark khi corpus version khác nhau.

### 4.5 GPU 4 GB

- Không giả định Qwen 8B và BGE-M3 FP16 luôn chạy đồng thời vừa VRAM.
- Bulk import: ưu tiên benchmark phương án unload LLM và dành GPU cho embedding.
- Online: benchmark ít nhất cấu hình LLM GPU + embedding CPU trước khi bật cả hai trên GPU.
- Chỉ bật FP16 khi runtime thật báo CUDA.
- Luôn ghi device, dtype, batch size, VRAM peak và throughput.

## 5. Quy trình triển khai

Chia thay đổi thành các đợt nhỏ:

1. Viết regression test tái hiện lỗi.
2. Sửa source nhỏ nhất giải quyết nguyên nhân gốc.
3. Chạy unit test.
4. Chạy integration test không phá dữ liệu.
5. Kiểm tra diff và các thay đổi sẵn có.
6. Kiểm tra job import/runtime trước restart.
7. Deploy có kiểm soát.
8. Test lại qua HTTP thật.
9. Cập nhật phần “Tiến độ triển khai” trong kế hoạch.

Không triển khai đồng thời hotfix Agent và migration Qdrant lớn trong cùng một bước.

## 6. Quy tắc sửa file và Git

- Giữ nguyên thay đổi có sẵn của người dùng.
- Luôn kiểm tra `git status --short` và diff của file trước khi sửa.
- Không dùng `git reset --hard`, `git checkout --` hoặc xóa thay đổi chưa xác định chủ sở hữu.
- Dùng patch nhỏ, dễ review.
- Không commit/stage/push nếu người dùng chưa yêu cầu.
- File tạm/test artifact phải được dọn sau khi dùng.
- Không chỉnh file ngoài workspace.

Nếu repo có `.codegraph/`, dùng CodeGraph trước grep/read để hiểu call path. Nếu không có, dùng `rg`/`rg --files`; không tự tạo index.

## 7. Chuẩn code

### Python

- Code chạy trên Python của backend image; tránh dùng tính năng vượt version runtime.
- Type hint cho public/internal boundary quan trọng.
- Không bắt `Exception` rồi im lặng; phải log hoặc trả degraded reason.
- Không dùng `time.sleep()` trong `async def`; dùng `asyncio.sleep()` hoặc chuyển polling ra worker.
- Không đặt state bền vững trong global RAM nếu chạy nhiều Uvicorn worker.
- Tách deterministic logic khỏi LLM để unit test không cần network.

### API

- Input sai: HTTP 4xx.
- Dependency lỗi: 502/503.
- Timeout: 504 hoặc response `degraded` có chủ đích.
- Không trả HTTP 200 với payload chỉ chứa trường `error`.
- Response Agent nên giữ contract:

```json
{
  "answer": "...",
  "status": "ok|degraded|error",
  "fast_path": null,
  "selected_agents": [],
  "agent_trace": [],
  "tool_results": [],
  "safety_result": {},
  "errors": [],
  "latency_ms": 0
}
```

### UI

- Nội dung user-facing phải là tiếng Việt có dấu.
- Không hiển thị stack trace hoặc thuật ngữ nội bộ như “MVP fallback”.
- Escape title/source/content từ Qdrant trước khi render.
- Hạn chế `unsafe_allow_html=True`.
- Dev tools/System phải ẩn ở production.
- Frontend timeout phải lớn hơn backend hard timeout.

## 8. Retrieval và RAG

- Tool-only query không được gọi RAG nếu tool đã đủ trả lời.
- Query gốc là retrieval query đầu tiên.
- Không mặc định tạo ba query cho mọi request.
- Medical safety query phải filter/boost `medical_safety` và loại recipe.
- Reranker chỉ bật khi chứng minh cải thiện MRR/NDCG trên eval set.
- Citation phải trỏ tới document thật trong retrieved context.
- Nếu context yếu hoặc không có, nói rõ thiếu dữ liệu.
- Không gọi hệ thống là “hybrid” nếu sparse/BM25 chưa thực sự tham gia.
- Không giữ BM25 riêng trong RAM của từng worker.

## 9. Test bắt buộc

### Unit test nhanh

PowerShell:

```powershell
# Môi trường Core riêng: không cài Agent.
python -m pip install -e './shared[dev]' -e './api-core[dev]'
python -m pytest api-core/tests/unit api-core/tests/integration shared/tests -q -p no:cacheprovider

# Môi trường Agent riêng, Python 3.11.
python -m pip install -e './shared[dev]' -e './agent-system[dev]'
python -m pytest agent-system/tests shared/tests -q -p no:cacheprovider

# Contract: môi trường riêng cài cả Core, Agent và data-pipeline.
python -m pytest api-core/tests/contract data-pipeline/tests -q -p no:cacheprovider
```

Các fast-path phải mock LLM/retrieval thành hàm gây lỗi để chứng minh chúng không bị gọi.

### Syntax

```powershell
python -m py_compile api-core/src/bodywise_core/api/app.py agent-system/src/bodywise_agent/agents/graph.py agent-system/src/bodywise_agent/llm/client.py api-core/src/bodywise_core/jobs/tasks.py
```

### Compose validation

```powershell
docker compose --env-file api-core/.env -f infra/docker-compose.infra.yml config --quiet
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f api-core/docker-compose.yml config --quiet
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f agent-system/docker-compose.yml config --quiet
docker compose --env-file infra/embed_serving/.env.serving -f infra/embed_serving/docker-compose.serving.yml config --quiet
docker compose --env-file frontend/.env -f frontend/docker-compose.yml config --quiet
```

### Runtime smoke test

Sau deploy, kiểm tra tối thiểu:

1. `GET /health`
2. lời chào;
3. BMI 72 kg/170 cm;
4. đau ngực + khó thở;
5. query InBody;
6. query nutrition;
7. query exercise;
8. query safety retrieval;
9. input âm trả 422.

Không dùng kết quả TestClient trong process thay cho test HTTP runtime.

## 10. Quality gate

### Agent P0

- Urgent safety P95 < 500 ms.
- BMI/tool-only P95 < 500 ms.
- Không LLM/search call ở fast-path.
- Không route rỗng.
- Không request chuẩn vượt 60 giây.

### RAG beta

- Router accuracy ≥ 95%.
- Recall@5 ≥ 90%.
- Strict top-1 relevance ≥ 75%.
- Safety Hit@5 = 100%.
- Recipe trong safety top 5 = 0.
- Citation precision ≥ 95%.

### Production candidate

- Không còn P0/P1.
- Không cross-user data leak.
- Auth/authz và rate limit hoạt động.
- Soak test không OOM/restart.
- Visual/accessibility không có lỗi nghiêm trọng.

## 11. Definition of Done

Một task chỉ hoàn thành khi:

- source đã sửa;
- test liên quan đã thêm và đạt;
- không làm hỏng test cũ;
- diff không có lỗi whitespace/syntax;
- runtime đã được deploy nếu task yêu cầu;
- HTTP smoke test sau deploy đạt;
- số liệu trước/sau được ghi lại;
- tài liệu tiến độ được cập nhật;
- blocker hoặc phần chưa test được nói rõ.

Nếu mới sửa source nhưng chưa restart container, trạng thái phải ghi là **source-ready, chưa deploy**, không được ghi “đã sửa hệ thống đang chạy”.

