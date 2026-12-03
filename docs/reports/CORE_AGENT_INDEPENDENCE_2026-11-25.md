# Tách Core API và Health Agent — 25/11/2026

## Quyết định và phạm vi

- `agent-system/src/` sở hữu graph ba specialist, harness, LLM/embedding adapter, RAG/Qdrant, health tools, web integration và corpus import/indexing. Wheel Agent cần package `bodywise-shared`, không cần `backend/src`.
- Core sở hữu API công khai, auth, ownership, consent, hồ sơ, history và PostgreSQL; chat, search, summarize, tools và corpus được chuyển qua HTTP nội bộ. Precheck khẩn cấp vẫn chạy trực tiếp tại Core trước DB, queue và network.
- `shared/src/bodywise_shared/` chứa safety/validation, contract, history bounding, trust admission và các primitive I/O/deadline. Nó không chứa graph, LLM, Qdrant hay lưu trữ nghiệp vụ.
- Tác vụ Celery prototype `bot_rag_answer_message` và `bot_route_answer_message` đã loại bỏ, không còn cơ chế chạy graph local. Khi cutover môi trường khác phải kiểm/drain task cũ; không replay mù yêu cầu ghi corpus.

## Harness và safety

Đã đọc và lần đường gọi của injection guard, citation checker, critic, retry, budget policy, privacy và composer. Các lớp này được giữ và chuyển cùng Agent: lọc context trước composer, kiểm evidence/claim sau sinh, giữ cảnh báo medical caution, giới hạn số call/thời gian và retry có điều kiện. Guard là heuristic, không chứng minh tính đúng y khoa. Đã bỏ log nội dung câu trả lời và chi tiết claim verification; chỉ log trạng thái/số lượng, có regression test.

Platform/harness generic cũ của `agent-system` đã bị xóa trong đợt dọn trước và không nằm trong Git. Không thể đọc lại hoặc khẳng định đã tích hợp các tính năng riêng của nó. Không tự phục dựng HITL, checkpointer hay FinOps chưa có đường dùng Health.

## Thay đổi ranh giới và corpus

Core chỉ cấp key service, không chuyển JWT người dùng/provider key cho Agent; Agent internal route kiểm key, giới hạn payload và deadline. Core giữ quyền admin và rate limit; Agent thực hiện staging admission, kiểm PII/review/alias, lock và receipt. Lỗi ghi một phần trả 502 kèm số lượng an toàn; timeout/connection failure ghi rõ kết quả chưa xác định, không retry tự động.

Agent mount `backend/artifacts/corpus_locks` dùng chung với các writer trên host; mọi writer/activation trên host hoặc máy khác phải trỏ tới cùng lock vật lý. Corpus snapshot/registry tiếp tục mount read-only. Không thay alias hay ghi collection trong đợt này.

Pipeline seed trước đây không truyền `content_type` và phiên bản tài liệu khi kiểm hồ sơ review. Đã truyền hai trường, chỉ chấp nhận review khớp nội dung, scope và version; test cả version thiếu/sai.

## Bằng chứng

- `VERIFIED_TEST`: 623 ca backend unit/integration + Agent + data pipeline, một cảnh báo Qdrant local, 56,68 giây. Sau đó kiểm tra Compose riêng 12 ca đạt, gồm regression default timeout và bind lock.
- `VERIFIED_RUNTIME` cô lập: hai image độc lập, không mount DB/corpus thật, dùng dữ liệu giả/SQLite và LLM none; HTTP hello, BMI, urgent, safety/auth, phân quyền corpus, search lỗi dependency và summary. Dữ liệu và hash image tại [evidence](evidence/core-agent-split-http-2026-11-25.json). Không phải kiểm thử tải.
- `VERIFIED_RUNTIME` triển khai local: đã build/recreate Core API, worker, scheduler và Agent; `/health` 200; `/health/ready` 200 cho PostgreSQL, auth schema, Valkey, Agent; Agent readiness xác nhận corpus release và embedding. CPU embedding model 384 chiều `float32`, model_loaded=true; Ollama `/api/tags` HTTP 200.
- Corpus trước/sau: `health_knowledge_e5_v1` green, 3.846 points; alias `nmk_chatbot_active` giữ nguyên. Worker active/reserved trống trước thay thế, không thấy import trong process/lock đã kiểm tra. Manifest release `rel-e5small-2026-11-18-v1-bcd3cb9369e0`.
- PostgreSQL thiếu bảng `auth_refresh_tokens`; đã tạo backup custom format ở `backend/artifacts/bodywise-pre-split-20261125.dump` (Git ignored), `pg_restore --list` đọc được, chưa diễn tập restore. Đã chạy migration `20261125_05_auth_refresh_tokens` trong transaction, xác nhận bảng và ledger. Backup chứa dữ liệu nhạy cảm và cần được bảo vệ theo chính sách lưu trữ của dự án.
- Runtime HTTP thật bằng token tổng hợp nội bộ: greeting `ok/general_chat` 55 ms, BMI 72 kg/170 cm `ok/inbody_tools` 14 ms, urgent `ok/urgent_safety` 4 ms; BMI tool 24,91, input âm 422, thiếu auth 401. Đây là từng lượt, không phải P95.
- Query InBody `degraded` sau 49,924 giây; lịch tập `degraded` sau 49,921 giây, log provider `ReadTimeout`. Nutrition `ok` 448 ms; câu có tiểu đường `ok/medical_caution` 1.425 ms. Mẫu này có 0 citation và không chứng minh grounding hay chất lượng lâm sàng.

## Còn thiếu

Chưa chứng minh Ollama hoàn thành đúng hạn cho các câu thông thường; cần đo model/device/VRAM và xử lý timeout. Chưa nghiệm thu citation precision, recall, P95/soak hay chất lượng y khoa; chưa thử toàn bộ frontend/browser, auth đăng nhập với tài khoản thật và phục hồi backup. Task bị worker crash có thể còn kẹt `processing`; chưa có reconciliation. Đây chưa phải production-ready.

## Kiểm tra lại Ollama sau khi người dùng chạy — 25/11/2026

Ollama `qwen2.5:3b` đang nạp trên GPU theo `ollama ps`. Hai lượt `/api/chat` trực tiếp với prompt ngắn, tối đa 48 token, trả HTTP 200 sau 5,53 và 4,28 giây. Không suy ra được nguyên nhân gốc của timeout ở lượt trước chỉ từ các phép đo này.

HTTP thật qua Core, identity tổng hợp, không truyền lịch sử: PBF trả `ok` sau 2,19 giây; trace ghi hybrid search 133,62 ms, composer 1.972,27 ms và 3 citation. Lịch tập trả `ok` sau 1,29 giây; composer 1.270,98 ms và hỏi thêm thông tin còn thiếu. Lượt PBF khác trả `supported`, 3 citation và 2 claim links; đây là kết quả guard của hệ thống, chưa phải đánh giá độc lập về chất lượng nguồn/claim. Urgent trả `urgent_safety` với risk `urgent`. Câu hỏi tiểu đường trả risk `medical_caution`, `evidence_status=insufficient`, không có citation. Mỗi phép thử chỉ một lượt, không phải P95 hoặc benchmark; chưa sửa source hay restart sau lượt kiểm tra này.
