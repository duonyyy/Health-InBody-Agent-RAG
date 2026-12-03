# Hợp nhất validation Core–Agent — 25/11/2026

## Thay đổi

`shared/src/bodywise_shared/batch_limits.py` là implementation duy nhất của giới hạn số tài liệu và tổng ký tự batch. Hàm thuần không import FastAPI, database hoặc Agent. Các biến INDEX_MAX_BATCH_DOCS/INDEX_MAX_BATCH_CHARS giữ mặc định 50/250000 và giới hạn clamp 1–100/1000–2000000. Nội dung/title/question/page_content được tính theo quy tắc cũ.

Core và Agent import cùng hàm; mỗi ứng dụng ánh xạ IndexBatchLimitError thành HTTP 422 với detail tiếng Việt và code index_batch_limit. Việc kiểm tra tại cả hai ranh giới vẫn được giữ: Core từ chối sớm, Agent kiểm lại khi nhận yêu cầu từ trusted service. Không bỏ kiểm tra admin, privacy admission, staging alias hoặc write receipt.

Constants cũ ở api.common re-export từ shared để không phá caller hiện hành. Helper get_app_dep của Agent chỉ trả default đã bỏ; các call trỏ thẳng tới hàm indexing. Bỏ _env_int và constants riêng không còn dùng trong Agent http_support. Core get_app_dep còn phục vụ dependency override nên giữ. Các compatibility module core.*, health.validation và harness.budget còn consumer nên chưa xóa.

Compose trước đây không truyền INDEX_MAX_BATCH_* vào hai dịch vụ; nay Core/worker/scheduler và Agent cùng nhận giá trị được cấu hình. Hai process có thể cố tình chạy config khác nhau nếu operator cấu hình độc lập; shared implementation không thay thế việc đồng bộ cấu hình deployment.

## Kiểm chứng

- Regression mới tái hiện 7 lỗi trước khi thêm shared module; sau sửa, toàn bộ suite backend/Agent/pipeline **634 passed**, 1 warning Qdrant local, 61,37 giây.
- Test Compose bổ sung và suite deployment config **13 passed**; xác nhận cả Core/worker/scheduler và Agent nhận cùng override 77 docs/3000 ký tự.
- Kiểm syntax và git diff --check đạt; Compose Core/Agent config --quiet đạt.
- Preflight triển khai: worker active/reserved trống, không thấy import process, lock trống; Qdrant green 3846 points, alias nmk_chatbot_active → health_knowledge_e5_v1; release rel-e5small-2026-11-18-v1-bcd3cb9369e0.

## Runtime

Đã build và recreate Agent, Core API, worker, scheduler; Core/Agent healthy và readiness 200. Cả hai process xác nhận validator_module = bodywise_shared.batch_limits. Agent HTTP `/internal/v1/documents/index` và `/internal/v1/data/import` với 51 tài liệu trả 422, code index_batch_limit, trước mọi ghi corpus. Core HTTP: greeting 200/general_chat 93 ms; BMI 200/inbody_tools 19 ms; urgent 200/urgent_safety 6 ms; BMI âm 422; RAG PBF 200/ok, 3 citation, 10.326 ms. Mỗi case một lượt, không phải P95/accuracy. Corpus sau triển khai vẫn green 3846 points; không đổi schema, alias hoặc nhập dữ liệu.

Đợt triển khai cũng đưa các thay đổi cleanup source trước đó của Core/shared vào image mới; frontend không được rebuild trong đợt này. Chưa kiểm E2E browser. Các lớp tương thích có consumer được giữ chủ động; không có mục tiêu xóa hết mọi file tương thích. Artifact test `.tmp-shared-batch`, `.tmp-batch-all`, `.tmp-batch-compose` còn trong workspace; cleanup nhiều cache/thư mục đã bị policy chặn ở đợt trước nên không lặp bằng công cụ khác. Log build/test đã dọn riêng.
