# Dọn code — 25/11/2026

## Phạm vi và phương pháp

Giữ các thay đổi chưa commit, không stage/commit/push/reset. Đã đọc AGENTS, các báo cáo Core/Agent và RAG hiện hành, roadmap, SETUP và README component. Không có `.codegraph/`; dùng rg, đọc caller, consumer, packaging và Dockerfile/Compose. Luồng giữ nguyên: frontend → Core API → Agent HTTP → graph/tools/LLM/RAG; worker chạy `jobs.tasks.celery_app`, chat qua cùng gateway, scheduler retention; Agent CLI và importer được đóng gói bằng pyproject.

## Bảng ứng viên và quyết định

| Đường dẫn / mục | Vai trò và consumer đã kiểm | Quyết định / bằng chứng | Rủi ro |
|---|---|---|---|
| `backend/.dockerignore` | Ignore khi build với backend làm context | Đã xóa. Compose hiện dùng repo root cùng `backend/Dockerfile.dockerignore`; Dockerfile COPY dùng prefix backend/shared. Không có consumer build hiện hành dùng file cũ. | Lệnh build cũ với context backend không còn là cách chạy hỗ trợ. |
| `shared/src/bodywise_shared/logging.py::generate_random_string`, `generate_request_id` | Helper sinh ID prototype | Đã xóa hai hàm và imports hashlib/secrets. Tìm toàn repo chỉ thấy định nghĩa và lời gọi nội bộ giữa hai hàm; không có caller, dynamic symbol config hay test sử dụng. `setup_logging`/formatter được giữ. | Nếu có consumer ngoài repo chưa biết thì cần dùng uuid/secrets trực tiếp; chưa xác minh consumer ngoài workspace. |
| `frontend/src/lib/mockData.ts::INITIAL_GOAL` | Goal mẫu không dùng | Đã xóa constant và import UserGoal riêng trong file. API chỉ import 5 bộ dữ liệu demo khác; type UserGoal vẫn được dùng bởi API/profile nên giữ type. Không xóa dữ liệu người dùng hay toàn bộ mockData. | Không có thay đổi API/state/runtime. |
| Imports không dùng ở `backend/src/memory/chat.py`, `memory/context.py`, `jobs/tasks.py` | Dư sau khi chuyển Agent | Đã gỡ os/call_with_supported_kwargs, re/unicodedata, uuid và Any/Dict/List tương ứng. Kiểm source và regression toàn bộ đạt. | Không đổi logic. |
| `__pycache__/*.pyc` tại source/test của backend, Agent, shared, pipeline; `.pytest_cache` | Cache sinh tự động | Chưa xóa: inventory 204 file cache tổng khoảng 2,90 MB. Automatic approval review chặn lệnh cleanup nhiều đường dẫn (`blocked by policy`). Không lách bằng shell/ngôn ngữ khác. | Cache chỉ ảnh hưởng dung lượng, không phải source. |
| `backend/scripts` | Thư mục trống | Chưa xóa do lệnh cleanup bị chặn cùng đợt. | Không ảnh hưởng runtime. |
| `.tmp-code-cleanup-tests/` | Artifact pytest tổng hợp do lượt này tạo | Chưa xóa do cleanup bị chặn. Log `.tmp-code-cleanup-tests.txt` đã xóa bằng thao tác riêng trên một file. | Chỉ là dữ liệu test tổng hợp, không được stage. |
| `core.cache`, `core.execution`, `core.http_client`, `core.utils` | Module tương thích | Giữ: test còn import; Core app còn dùng setup_logging qua core.utils. | Xóa sẽ gây lỗi import/consumer. |
| `health.validation`, `harness.budget`, `health_app.py` | Compatibility boundary | Giữ: test/entrypoint và cách chạy được tài liệu hóa vẫn dùng. | Không đồng nghĩa code chết. |
| `frontend/src/lib/mockData.ts` còn lại | Demo mode tường minh | Giữ: api.ts còn import profile/measurements/checkins/memory/corpus demo. | Xóa sẽ hỏng build/demo. |
| `scripts/generate_assets.py` | Tạo asset thương hiệu | Giữ: công cụ CLI độc lập tạo SVG/PNG/favicon, không phải module cần import lúc chạy. | Chưa được yêu cầu bỏ khả năng tái tạo asset. |
| `.audit-e5-cache`, `.venv`, `.next`, model/corpus/artifacts, database/backup/migrations/env | Dữ liệu/môi trường/build hoặc bằng chứng | Giữ; cache model và các đường dẫn chứa dữ liệu không thuộc whitelist xóa. | Không xóa theo tên cache hoặc vì không thấy import. |

## Dependency và config

Không gỡ package dependency; chưa có bằng chứng cài sạch cho từng dependency để bảo đảm việc bỏ constraint không gây drift. Chỉ xóa Docker ignore cũ; giữ cả hai Dockerfile-specific ignore hiện hành. Không đổi contract, auth, safety, owner, schema hay corpus.

## Kiểm chứng

- Python backend unit/integration + Health Agent + data pipeline: **627 passed**, một warning Qdrant local, **63,46 giây**; có safety, ownership, memory và Core–Agent boundary.
- Frontend: **14 test đạt**, `npx tsc --noEmit --incremental false` exit 0.
- AST syntax: **125 file Python** đạt.
- Compose Core, Agent, frontend: config --quiet đạt, không in secret.
- HTTP runtime hiện hành: Core readiness **200**, PostgreSQL/auth schema/Valkey/Agent đều true; frontend `/` **200**.
- `git diff --check` đạt sau sửa source.

## Trạng thái triển khai và giới hạn

Source cleanup đã sửa và kiểm thử. Không build/restart/deploy trong lượt dọn này vì chỉ gỡ code không có consumer, import thừa và cấu hình build cũ. Container vẫn chạy image đã triển khai trước; HTTP trên không chứng minh image chứa cleanup mới. Không thay logic chạy, không import lại hay đổi alias/collection/volume/schema/env. Không coi test pass hoặc readiness là production-ready. Cleanup cache/thư mục test còn bị chặn như bảng trên; không xác minh E2E browser trong nhiệm vụ này.
