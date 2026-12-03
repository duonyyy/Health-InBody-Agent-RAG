# Triển khai OCR MVP — 2026-12-03

## Kết quả

Đã sửa source và deploy Core/OCR/frontend. HTTP thật qua Core, auth và consent gọi PaddleOCR CPU, đọc đủ 7 field của **một ảnh tổng hợp**, có line ID/bbox/raw evidence. Sau người dùng xác nhận, measurement được lưu PostgreSQL và đọc lại đúng ngày/chỉ số, gồm giá trị 0 và nước cơ thể. Trước xác nhận không có measurement mới.

Đây là tính năng thử nghiệm local có kiểm tra thủ công. Chưa có tập phiếu thật để đánh giá accuracy và chưa xác minh thao tác browser E2E.

## Source thay đổi

- OCR `inbody/parser.py`: gắn nhãn–số–đơn vị cùng dòng/ô kế phải; từ chối target/range/history, số sai miền/đơn vị và xung đột; evidence lấy từ engine, không từ LLM. Regression số bịa thất bại trước sửa và đạt sau sửa.
- `extractor.py`: deterministic path không gọi LLM; giữ partial có cảnh báo khi trang sau lỗi; lỗi engine toàn bộ trả dependency error. Adapter/client/prompt LLM vẫn giữ cho nghiên cứu template, không ghi đè số trên đường hiện hành.
- Schema v2 và Core `api/ocr_contract.py`: khóa field/version/range/finite/confidence/evidence/partition, giữ tương thích envelope v1 có giới hạn. Core không import engine OCR.
- Preprocess: EXIF, kích thước ảnh, bbox chuẩn hóa; timeout và raster size khi bật PDF. PDF mặc định tắt và chưa có kiểm chứng PDF thật.
- `/health` liveness không load model; `/ready` Paddle/key thiếu trả 503; Compose kiểm readiness. Internal key bắt buộc trong Compose; bận xử lý trả 429. Core fallback URL đồng bộ `ocr-paddle-api`.
- Frontend giữ ảnh, evidence, warnings/unresolved và 7 field. Bổ sung ngày giờ đo, xác nhận chủ động, chống bấm đúp, giữ draft khi lưu lỗi, revoke preview/abort và timer cleanup. Chuyển nhập tay đã nối; transport giữ số 0.
- Docker thêm constraints OpenCV 4.11.0.86 để tương thích NumPy 1.x. Runtime xác minh PaddlePaddle 2.6.2, PaddleOCR 2.10.0, NumPy 1.26.4; Python image 3.10. Không cài đè package host.
- Cập nhật OCR README, SETUP, roadmap và fixture tổng hợp không PII. Key local trong `config/.env.ocr` đã gitignore, không ghi vào report/log; Core/OCR dùng cùng file.

## Kiểm chứng

| Nhóm | Kết quả |
|---|---|
| OCR + gateway + contract Core | 67 passed, gồm số bịa/nhầm target/đơn vị, conflict, partial, file/PDF mocked và auth |
| Core unit/integration + shared | 171 passed in 19.04s |
| Agent + shared (process riêng) | 438 marker PASS, kết thúc thành công; warning Qdrant local không hỗ trợ payload index |
| Core–Agent contract + data-pipeline | 68 passed in 93.09s, 1 warning Qdrant local |
| Frontend | 20 test đạt; TypeScript và eslint các file OCR/transport đạt |
| Build | Core, OCR và frontend image đã build; frontend production compile/TypeScript đạt |
| HTTP Core health/readiness, OCR readiness, frontend | 200. Core readiness đúng là `/health/ready`; `/ready` trả 404 và đã sửa đường probe |
| HTTP auth/consent | Register thử 201; upload thiếu consent 409; tài khoản khác đọc measurement trả 404 |
| HTTP upload | 200, parser v2, 7 field kèm evidence; file PNG hỏng 400 |
| HTTP confirmation/persistence | Trước confirm danh sách rỗng; POST 201, GET 200; sửa body_water=39 và bfm=0 đọc lại đúng; input âm 422; DELETE fixture 204 |
| Smoke Core–Agent | Greeting/BMI/urgent HTTP 200, status ok; urgent fast-path khoảng 6ms trong một lượt, không phải P95 |
| Câu dinh dưỡng qua Agent | HTTP 200, status ok, không fast-path, khoảng 13.98s, 0 citation. Không dùng kết quả này làm bằng chứng RAG/citation quality |
| Browser E2E | NOT VERIFIED: công cụ CUA lỗi `failed to write kernel assets` khi mở browser |
| Phiếu thật/accuracy/ảnh khó/PDF thật/soak | NOT_RUN; fixture tổng hợp không thay thế tập đánh giá thật |

Không cộng các nhóm test thành một tổng duy nhất vì shared/gateway được chạy lặp. Các lượt gộp toàn repo trước đó gặp collision tên module, đầy ổ đĩa hoặc không đạt; không dùng chúng làm acceptance. Kết quả trên là các nhóm chạy riêng sau khi phục hồi dung lượng.

## Runtime và dữ liệu

Image ID/running và health được ghi trong [runtime evidence](evidence/ocr-runtime-2026-12-03.json). Core mới `ff5b6beb...`, OCR `6abe5f15...`, frontend `f0e91905...` đã được container sử dụng. Worker/scheduler dùng cùng build Core; Agent/embedding dùng image hiện có, không sửa graph/RAG.

Qdrant trước/sau 3846 points, green; alias `nmk_chatbot_active` vẫn trỏ `health_knowledge_e5_v1`. Release `rel-e5small-2026-11-18-v1-bcd3cb9369e0`. Không import hoặc đổi collection. Trước khởi động đã kiểm tra không có host importer/worker đang chạy và các container liên quan đang dừng; thông tin trong predeploy evidence.

Ổ C từng đầy khi build song song, Docker lỗi I/O và lượt test đó không hợp lệ. Người dùng đã giải phóng dung lượng; sau đó build tuần tự thành công. Không prune Docker, xóa volume/model/corpus hay dữ liệu có sẵn. Không commit/stage/push. Hai tài khoản synthetic được disable, thu hồi refresh token và soft-delete, xóa measurement thử; file chứa token thử đã xóa. Giữ model Paddle tải lần đầu và fixture tổng hợp có chủ đích.

## Phần còn lại

1. Dùng phiếu thật được phép sử dụng, ẩn PII; đo accepted-field precision/recall/coverage/manual correction theo từng template. Chưa quảng bá hỗ trợ mọi mẫu.
2. Kiểm tra browser tương tác khi công cụ hoạt động: upload → highlight → sửa số/ngày → confirm → reload lịch sử.
3. PDF giữ tắt; chưa có đánh giá Poppler thật. Budget giữa trang không phải hard kill native Paddle; chưa benchmark latency/RAM/soak.
4. Local OCR đã bật để thử MVP, bắt buộc đối chiếu; chưa đạt gate mở công khai hoặc production. Npm ci ở lượt trước báo một advisory critical; chưa audit/phân loại dependency đó trong phạm vi OCR, không tự chạy audit fix.

Rollback: tắt FEATURE_OCR_UPLOAD trong file local và recreate Core có kiểm tra import/runtime; giữ measurement đã xác nhận, volume, model và corpus.

Evidence: [OCR output](evidence/ocr-http-2026-12-03.json), [confirmation](evidence/ocr-confirmation-2026-12-03.json), [owner/Agent](evidence/ocr-extra-http-2026-12-03.json), các log build/test cùng thư mục.
