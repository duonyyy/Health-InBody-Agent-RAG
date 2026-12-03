# Cải tạo cấu trúc BodyWise — 02/12/2026

## Kết quả và giới hạn

**VERIFIED_SOURCE / VERIFIED_TEST / VERIFIED_RUNTIME local** cho phần namespace,
packaging, test ownership, shared, memory và frontend API đã sửa. Core API, Agent,
worker, scheduler và frontend đã nhận image mới; đã thử HTTP và browser thật.
Đây không phải kết luận production-ready hoặc đã đạt quality gate RAG beta.

Workspace có nhiều thay đổi chưa commit từ trước. Giữ nguyên chúng; không stage,
commit, reset, checkout, clean hoặc push. Các dòng `backend/*` bị Git báo deleted
phải đọc cùng source mới trong `api-core`, `agent-system`, `shared`; không coi là
đã mất code. Không có `.codegraph/`, dùng rg và source/caller hiện hành.

## Cấu trúc và mapping đã thực hiện

| Source trước đợt này | Source hiện hành / xử lý |
|---|---|
| `bodywise_core/core/config.py` | `bodywise_core/config.py`; chỉ DB, queue và gateway deadline |
| `bodywise_core/core/rate_limit.py` | `bodywise_core/runtime/rate_limit.py` |
| Core `core/{cache,execution,http_client,utils}.py` | Caller import shared trực tiếp; xóa 4 shim và init cũ |
| Agent `agent_core/config.py`, `response_cache.py` | `bodywise_agent/config.py`, `runtime/response_cache.py` |
| Shared `schemas.py`, `agent_contract.py` | `contracts/requests.py`, `contracts/agent.py`; thêm DTO `contracts/memory.py` |
| Shared `safety.py`, `urgent.py`, `validation.py`, `trust.py` | `safety/{medical,urgent,validation,trust}.py` |
| Shared `budget`, `execution`, `http_client`, `cache` | `runtime/{budget,execution,http,cache}.py` |
| Provider retry classifier trong shared budget | Agent `harness/layers/retry.py`; shared chỉ giữ deadline/primitive |
| Agent `harness/budget.py` | Xóa shim, chuyển caller sang primitive thật và retry layer; giữ cơ chế deadline |
| Agent `memory_context.py` | `memory/context.py`; thêm `memory/proposals.py`, không import DB |
| Core `store.propose_from_turn` | Agent nhận diện ứng viên; Core `accept_candidates` kiểm và lưu batch atomic |
| Pipeline bridge `data_pipeline.__path__` | Package thật `data-pipeline/src/data_pipeline/`; bỏ sys.path bridge |
| Pipeline `src/*`, `configs/pipeline_config.py` | Các module cùng trách nhiệm dưới package; cấu hình `config.py`, CLI `cli.py` |
| `data-pipeline/run_pipeline.py` | Giữ alias CLI được hướng dẫn, gọi package đã cài |
| Agent `main.py`, `health_app.py`, `requirements-health.txt` | Chuyển hết caller/test/runbook; bỏ alias/wrapper không còn consumer |
| Frontend `lib/api.ts` | 11 module: client, auth, health, chat, profile, goals, measurements, OCR, checkins, memory, search |

Core ASGI là `bodywise_core.api.app:app`; Agent là `bodywise_agent.app:app`, CLI
`bodywise-agent` / `python -m bodywise_agent`. Core image không dựa PYTHONPATH source.
Giữ tên task serialize `jobs.tasks.llm_handle_message`, `jobs.tasks.purge_memory`;
worker/beat dùng `bodywise_core.jobs.tasks.celery_app`. Không purge queue.

Shared có README mô tả ownership và cấm dependency ngược. Cấu hình composer,
retrieval và retry đã về Agent. Metadata Core không tự nhận env riêng là trạng
thái Agent: runtime budget chưa probe được đánh dấu `available=false`.

Bản đồ [322 hàm test được chuyển](evidence/project-rehabilitation-test-map-2026-12-02.json)
đối chiếu đủ 409 hàm test baseline; không thiếu hàm baseline. 637 ca ban đầu được
giữ, tổng cuối là 656 ca. Test Core không thêm Agent vào sys.path; contract có
fixture riêng. Agent/shared/pipeline được kiểm độc lập. [Mapping frontend](evidence/project-rehabilitation-frontend-map-2026-12-02.json)
ghi hash của 35 khai báo khi tách; logic token/refresh và auth transport giữ tại client.

Không xóa harness, safety guard hoặc test để vượt gate. Giữ các module nghiệp vụ
corpus lifecycle, search, claim guards, LLM và personalization đang dùng; không
chia tiếp chỉ theo số dòng hoặc đổi thuật toán retrieval cùng đợt chuyển ownership.
`ARCH.MD` giữ như lịch sử vì còn link; thêm hướng dẫn sang `docs/architecture.md`.
Root README, SETUP, AGENTS, docs index và README component đã cập nhật.

## Memory đúng ranh giới

Core truy vấn snapshot đúng owner, consent, confirmation và retention. Agent nhận
snapshot JSON có giới hạn, chọn fact liên quan còn hạn và dựng context/recall.
Agent chỉ gửi tối đa 3 `memory_candidates` dạng `kind`/`text`; không gửi quyền gán
owner hoặc message nguồn, không suy bệnh sử hoặc tự xác nhận fact.

Core bỏ trường ứng viên nội bộ khỏi response công khai, lưu turn trước rồi gắn
nguồn từ message/conversation do chính Core tạo. Core kiểm lại consent, loại fact,
trích đoạn nguyên văn và owner. Batch đề xuất dùng một transaction; sai một mục
thì rollback, không trả thành công với phần đã ghi dở. Response công khai chỉ có
`memory_proposals` đã lưu `pending`. Người dùng vẫn phải xác nhận.

Regression gồm giả owner/source, sai kind, thông tin không có trong lời người dùng,
conversation khác, duplicate, consent đổi, lưu turn lỗi, fact hết hạn/pending,
snapshot không được phép và selection không sửa snapshot gốc. Urgent vẫn trước
DB/queue/HTTP; không thêm LLM call bắt buộc cho greeting/BMI/urgent. PostgreSQL local
vẫn là nguồn chuẩn, không dùng Zep.

## Lỗi thật tìm được và đã sửa khi nghiệm thu

1. **Wheel lấy lại module cũ từ build cache:** wheel build tại component có thể
   gom file đã chuyển còn trong `build/lib`. Thêm `scripts/build_python_wheels.py`
   build từ bản sao source sạch và đối chiếu chính xác mọi module với source.
   Bốn wheel đã build và qua đối chiếu: shared 18, Core 39, Agent 71, pipeline 19 module.
2. **Dependency Agent lệch môi trường test:** ghim Qdrant client 1.10.1 thiếu
   `UpdateStatus.WAIT_TIMEOUT`. Đồng bộ 1.19.1 và chạy suite trong image thật.
   Bỏ `langchain`/`langchain-community` sau kiểm caller; splitter dùng trực tiếp
   `langchain-text-splitters==0.2.4`, `langchain-core==0.2.43`. Giữ lớp splitter
   đang dùng, không đổi chunk algorithm; Agent image không còn SQLAlchemy/Celery.
3. **DB thiếu migration task:** local chỉ có `chat_tasks(id,user_id,expires_at)`;
   async dispatch 503 dù DB/auth ready. Backup custom format ở
   `api-core/artifacts/bodywise-pre-task-schema-20261202.dump`, Git ignored;
   `pg_restore --list` đọc được. Áp dụng migration sẵn có
   `20261123_04_chat_task_idempotency.up.sql` trong transaction với lock/statement
   timeout. Không viết migration thay thế hoặc reset DB. Readiness nay kiểm cả
   schema task; regression thiếu/có schema đã tái hiện trước sửa. Chưa restore-test.
4. **Polling dùng sai Celery app trong executor thread:** tái hiện runtime cho
   `app_matches=false`, backend `DisabledBackend`. Sửa factory kết quả gắn tường
   minh với Core Celery app; regression đặt một app khác trong thread thất bại
   trước sửa, đạt sau sửa. HTTP async dispatch/poll `SUCCESS` đã đạt.
5. **UI BMI bị hở khoảng thập phân:** 24,91 hiển thị nhãn ≥25, 22,95 bị đẩy nhóm.
   Sửa các cận `<23`, `<25`, nhãn và gauge đồng nhất; tính BMI hai chữ số như Core.
   Không thay ngưỡng đang dùng. Test tái hiện trước sửa và browser sau deploy đạt.
6. **Form đo điền số liệu mẫu:** bỏ mặc định 72,4 kg / SMM / BFM / PBF / VFL và
   chiều cao giả. Chỉ kế thừa chiều cao đã có trong measurement/profile owner.
   Bỏ BMR suy từ tuổi 27/nam vốn không có dữ liệu xác nhận. Regression render form
   không số đo và browser sau deploy đã chứng minh trường đo trống.

## Kiểm chứng đã chạy

| Kiểm tra | Kết quả |
|---|---|
| Host `pytest api-core/tests agent-system/tests shared/tests data-pipeline/tests --import-mode=importlib -q -p no:cacheprovider` | **656 passed**, 1 warning Qdrant local, 51,09 giây ở lượt cuối |
| Core image Python 3.10, chỉ Core/shared + dev test dependencies | **152 passed, 9 skipped** (Docker CLI không có trong container), pip check đạt |
| Agent image Python 3.11, chỉ Agent/shared | **438 ca**, exit 0; pip check đạt, không cần Core/SQLAlchemy/Celery |
| Pipeline wheel trong Agent image, cwd `/tmp`, không PYTHONPATH | **23 passed**; import từ site-packages, CLI `--help`, pip check đạt |
| Contract riêng trên host | **45 passed**, 28,94 giây; không dựa conftest pipeline |
| Import image `python -I` | Core không có Agent/LLM/Qdrant SDK; Agent không có Core/DB/worker libraries |
| `scripts/build_python_wheels.py --output api-core/artifacts/rehabilitation-wheels-20261202` | Bốn wheel build sạch, module inventory khớp source |
| Frontend `npm test` | **16 passed**; giữ 14 ca cũ, thêm 2 regression UI |
| Frontend TypeScript và lint các module đã đổi | Đạt; không có warning ở phần đã lint |
| Frontend production build | Đạt trong Docker image cuối; TypeScript/static generation hoàn tất |
| Compose quiet | Infra, Core, Agent, embedding và frontend đạt; không in env/secret |
| Syntax và diff | Kiểm riêng cuối đợt; xem ghi chú kết thúc bên dưới |

Host dùng môi trường có sẵn không được coi là chứng minh dependency sạch.
Bằng chứng môi trường sạch đến từ image Python 3.10/3.11 và wheel/site-packages;
không kế thừa host site-packages. Các warning local Qdrant không phải server E2E.

## Triển khai và HTTP thật

Trước cutover: các app/worker cũ đang dừng, không thấy host importer hoặc lock file;
queue/unacked trống. Khởi động đúng container infra hiện hữu rồi đọc corpus.
Worker active/reserved/scheduled trống trước lần cutover Core sau hotfix.
Giữ Docker project `backend`, `agent-system`, `frontend`, `infra`, một scheduler,
network và volume cũ; tên project backend là danh tính deployment, không phải folder source.

| Runtime đã nhận code mới | Image ID |
|---|---|
| Core API / worker / scheduler | `9e1c650ba2062bf89eb1ad593d19298f6442285828f5da759731218ba24bd81a` |
| Agent | `1d37dc8915602f1fb9d81ba7c30581010be1905aef4ad5c1679304ad93a8d29e` |
| Frontend cuối | `35681e0144058eea510f02a3878e1a881493724d33c21adcadf4e2ab54ef395b` |

[HTTP evidence](evidence/project-rehabilitation-http-2026-12-02.json) có **44 lượt
kiểm, gồm teardown**, status passed: health/readiness; register/login, refresh rotation
và replay 401; thiếu auth/header giả 401; greeting/BMI/urgent; input âm 422; PBF,
nutrition, exercise, medical caution và search; memory pending → confirm → recall;
owner khác không đọc conversation/fact/measurement/task; async dispatch → poll thành công.
Bằng chứng trước migration và trước polling fix được giữ cạnh file cuối, không gọi là pass.

PBF: `ok`, 3 citation và guard tự báo supported. Nutrition: insufficient/0 citation;
medical caution: insufficient/0 citation do nguồn chưa qua review y khoa. Đây không
phải phép đánh giá độc lập relevance, grounding hoặc citation precision.
Agent HTTP riêng: key thiếu/sai 401, đúng 200; batch 51 document trả 422 trước write.

[Latency](evidence/project-rehabilitation-latency-2026-12-02.json): mỗi fast-path 20
request tuần tự khi local nhàn; urgent P95 **5,36 ms**, BMI P95 **15,94 ms**. Không
phải kiểm tải hoặc P95 production. Embedding CPU, float32, 384 chiều, model_loaded;
Ollama local phục vụ model đã cấu hình. Chưa đo VRAM peak/throughput bulk import.

[Runtime/corpus evidence](evidence/project-rehabilitation-runtime-2026-12-02.json):
Core và Agent readiness 200; PostgreSQL/auth/task schema, Valkey và Agent dependency
đạt. Corpus vẫn `health_knowledge_e5_v1`, **3.846 points, green**, alias không đổi.
SHA256 release, snapshot BM25 và registry giữ nguyên; không import/activate corpus.
Readiness không đồng nghĩa LLM đã load; các câu HTTP RAG trên mới là bằng chứng LLM thực thi.

## Browser thật

Đã dùng UI tại `http://127.0.0.1:3000` với identity tổng hợp để đăng ký, đăng nhập,
đăng xuất và reload giữ phiên; BMI 24,91, urgent banner; lưu hồ sơ/consent; tạo sở
thích qua chat, xem pending và xác nhận fact; tạo measurement và xem dashboard/history.
Sau deploy UI fix, xác minh lại BMI không bị gán ≥25 và form không điền số đo mẫu.
Không thay bằng HTTP GET `/` 200. Chưa chạy toàn bộ keyboard/accessibility/mobile matrix,
OCR thật hoặc thao tác xóa fact vĩnh viễn bằng browser; xóa fact đã kiểm qua HTTP.

## Cleanup và phần giữ lại

- Xóa shim/alias và cache `.pyc` trong bốn folder namespace/test cũ đã không còn source.
- Dọn `.next` host đã xác minh chỉ là artifact build, khoảng **183 MB**; frontend chạy
  image riêng. Ổ C từng đầy trong lúc nghiệm thu; không prune Docker/volume/model.
- Các `build/` cũ không bị xóa: automatic approval review từ chối hành động với
  **blocked by policy**. Không lách; clean-wheel script không dùng chúng. Các `.tmp-*`
  cũ từng bị chặn vẫn giữ. Không coi chúng là dữ liệu đã được phép xóa thêm.
- Giữ dump, corpus, registry, BM25, manifest/checkpoint, migrations, model và env.
- [Teardown fixture](evidence/project-rehabilitation-fixture-cleanup-2026-12-02.json):
  chỉ 8 username ngẫu nhiên được tạo trong đợt này; vô hiệu hóa credential, revoke
  refresh và soft-delete owner thử; dọn fact/conversation/task thử, soft-delete
  measurement thử. Không chạm account sẵn có. Redis task result hết hạn theo TTL.
- Xóa các script tạm tách code/chạy probe do đợt này tạo sau khi lưu evidence;
  giữ clean-wheel builder như công cụ build có chủ đích.

## Phần chưa chứng minh / việc nghiệp vụ còn lại

Chưa đánh giá recall/relevance/citation bằng nhãn độc lập, chưa có review y khoa mới,
chưa soak/load/restore-test, chưa hoàn thiện reconciliation task sau worker crash.
OCR E2E và toàn bộ browser/a11y matrix chưa chạy. Không suy các phần đó đã xong
vì test pass hoặc đổi cấu trúc. Các hotspot nghiệp vụ chưa được tách sâu ngoài memory;
không công bố đây là đợt viết lại toàn bộ implementation.

Kiểm tra kết thúc: syntax của 148 file Python trong source và clean-wheel builder đạt;
`git diff --check` đạt. Các service triển khai đang chạy; không stage/commit/push.
