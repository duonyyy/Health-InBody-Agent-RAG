# Kế hoạch nâng cấp OCR InBody cho MVP

**Ngày khảo sát:** 2026-12-02. **Cập nhật triển khai:** 2026-12-03 — đã sửa parser/evidence, contract Core và UI; đã build/deploy và kiểm thử HTTP với Paddle thật trên ảnh tổng hợp. Chưa nghiệm thu tập phiếu thật và browser E2E. Xem [báo cáo triển khai](../reports/OCR_MVP_IMPLEMENTATION_2026-12-03.md).

Mục tiêu là giúp một người dùng tải phiếu InBody, đối chiếu từng chỉ số với ảnh và lưu đúng lần đo. Giữ PaddleOCR + text LLM hiện có; ưu tiên sửa tính đúng đắn và trải nghiệm xác nhận trước khi cân nhắc đổi model. Chưa có dữ liệu để kết luận engine hiện tại nhận dạng tốt hay kém trên phiếu thật.

## 1. Luồng đã lần từ source

```text
InBodyDashboard → OcrScanner → uploadInBodyOcrFile
  → POST Core /me/inbody-ocr [auth + feature flag + health consent]
  → POST OCR /ocr/inbody [internal key khi đã cấu hình]
  → prepare_upload_images → PaddleOcrReader.read
  → to_plain_text → OllamaClient.generate
  → _validated_field → InBodyResponse(needs_confirmation)
  → frontend chuyển thành Partial<InBodyMeasurement>
  → người dùng chỉnh số, bấm xác nhận
  → saveInBodyMeasurement → POST Core /me/measurements
  → MeasurementCreate → create_measurement → PostgreSQL theo owner
```

OCR không đi qua Agent graph. Giữ cách tách này: Core quản lý quyền và lưu dữ liệu; dịch vụ OCR nhận diện/trích xuất; frontend đối chiếu; Agent chỉ sử dụng measurement đã xác nhận qua cơ chế hiện có.

Các nhóm đã đọc:

| Phần | File và điểm thực thi |
|---|---|
| OCR HTTP | `ocr-paddle-services/src/inbody_ocr/main.py`, `api/routes.py`, `api/dependencies.py` |
| Nhận diện và LLM | `clients/paddle.py` (`OcrLine`, `PaddleOcrReader`), `clients/ollama.py` (`OllamaClient`) |
| Tiền xử lý, bố cục | `imaging/preprocess.py` (`prepare_upload_images`), `imaging/layout.py` (`to_plain_text`) |
| Trích xuất, contract | `inbody/extractor.py` (`extract`, `_validated_field`), `inbody/prompts.py`, `inbody/schemas.py`, `common/json.py` |
| Cấu hình/build | OCR `config.py`, `pyproject.toml`, `Dockerfile`, `compose.yaml`, `.env.example`, `README.md`; `api-core/docker-compose.yml` |
| Gateway | `api-core/src/bodywise_core/api/inbody_ocr.py`; đăng ký route trong `api/app.py` |
| Consumer UI | `frontend/src/components/inbody/{OcrScanner,InBodyDashboard}.tsx`, `frontend/src/lib/api/{ocr,measurements}.ts`, `frontend/src/types/index.ts` |
| Lưu dữ liệu | Core `api/personalization.py`, `persistence/{schemas,models,personalization_service}.py` |
| Kiểm thử | Toàn bộ OCR tests; Core `test_inbody_ocr_gateway.py`, `test_ocr_http_pooling.py`; tìm consumer/test frontend |

Đã đối chiếu `AGENTS.md`, roadmap README/P0/P1/P2, `SETUP.md`, README Core/frontend/OCR và kiến trúc hiện hành. Không có `.codegraph/`, đã dùng `rg`. Worktree có nhiều thay đổi chưa commit; khảo sát không sửa source ứng dụng, env, dữ liệu hoặc deployment.

## 2. Bằng chứng hiện tại

| Kiểm tra ngày 2026-12-02 | Kết quả và giới hạn |
|---|---|
| OCR + Core gateway/pooling | **25 passed in 3.77s**: 18 OCR, 7 Core. OCR engine/LLM được giả lập trong các test tương ứng; không chứng minh đọc phiếu thật. |
| Compose OCR với `.env.example`, `config --quiet` | Exit 0; chỉ chứng minh cấu hình hợp lệ, không chứng minh kết nối/model hoạt động. |
| Probe số không có trong OCR | Dòng OCR tổng hợp `Weight 72.5 kg`; LLM giả trả `value=82.5, raw_text="82.5 kg"`. `extract()` vẫn nhận 82.5, warnings rỗng. |
| Probe nhầm số mục tiêu | Chỉ có dòng `Target Weight 82.5 kg`; LLM giả chọn làm cân nặng hiện tại. `extract()` vẫn nhận 82.5, warnings rỗng. |
| Probe contract Core | `OcrResult.model_validate` nhận cả key `unknown_metric`, value -1, raw_text rỗng và confidence 5. Gateway kiểm tra document/status nhưng chưa khóa đầy đủ field/value. |
| Probe health khi dependency hỏng | TestClient giả lập Paddle/Ollama unavailable: `/health` trả **200**, body `degraded`. Healthcheck Compose chỉ kiểm HTTP nên có thể vẫn báo healthy. |
| Probe PDF hai trang/lỗi trang 2 | Trang 1 trích xuất được; LLM trang 2 ném `OllamaTimeoutError`; toàn bộ `extract()` ném lỗi, không trả kết quả trang 1. |
| Docker inventory | Core, Agent, frontend và hạ tầng dự án đều ở trạng thái Exited tại thời điểm đọc; không thấy container OCR trong danh sách. Không start/restart. |
| Runtime OCR thật, PDF/Poppler thật, browser E2E | **NOT_RUN**. Chưa đo accuracy, RAM, latency hoặc xác nhận model Paddle/Ollama trong image OCR. |

Baseline dùng Python host **3.13.2**, FastAPI **0.140.0**, NumPy **2.3.5**, PaddlePaddle **3.3.1**, PaddleOCR **3.7.0**. Môi trường này khác image Python 3.10 và dependency khai báo (`numpy<2`, PaddlePaddle/PaddleOCR `<3`, FastAPI `<1`). Vì vậy 25 test đạt chỉ là kiểm tra logic host; không phải bằng chứng dependency của image tương thích. Không cài đè hoặc hạ phiên bản Python host trong lượt khảo sát.

Lệnh baseline, chạy từ root trong PowerShell:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH=(Join-Path (Get-Location) 'ocr-paddle-services/src')
python -B -m pytest ocr-paddle-services/tests api-core/tests/unit/test_inbody_ocr_gateway.py api-core/tests/unit/test_ocr_http_pooling.py -q -p no:cacheprovider
docker compose --env-file ocr-paddle-services/.env.example -f ocr-paddle-services/compose.yaml config --quiet
```

## 3. Vấn đề cần giải quyết theo thứ tự

P1/P2 dưới đây là ưu tiên của đợt OCR, không phải kết luận phân loại toàn bộ dự án.

| ID | Mức | Bằng chứng và tác động | Hướng xử lý |
|---|---|---|---|
| OCR-01 | P1 | `extractor.py:extract/_validated_field` chỉ so số với raw_text của LLM, không so `ocr_lines`; cả số lẫn raw_text có thể bị bịa. | Ràng buộc field với line ID/bbox có thật; kiểm số, nhãn, đơn vị và vùng hiện tại. Không đủ evidence → unresolved. |
| OCR-02 | P1 | Prompt cấm Target/Normal Range nhưng validator không thực thi; probe nhầm Target vẫn qua. | Parser nhãn/vị trí cho mẫu hỗ trợ; không chọn chỉ vì số xuất hiện đâu đó trên trang. LLM chỉ chọn candidate có evidence. |
| OCR-03 | P1 | `ocr.ts` bỏ `raw_text`, page, warnings, unresolved, parser version; `OcrScanner` ẩn ảnh ở bước review và luôn báo “Bóc tách thành công” khi có object, kể cả rỗng. | Giữ nguyên OCR response trong draft; cho xem ảnh + evidence + trạng thái từng field; kết quả rỗng phải nói không đọc được. |
| OCR-04 | P1 | Service có `body_water_l`; mapper/UI bỏ mất. OCR không trả `bmi` nhưng mapper vẫn đọc. `saveInBodyMeasurement` dùng truthiness làm mất SMM/BFM/PBF bằng 0. | Hoàn thiện 7 field từ quét tới lưu, giữ 0; BMI tiếp tục do Core tính từ height/weight, không suy diễn từ LLM. |
| OCR-05 | P1 | OCR UI không có ngày đo; transport tự đặt `measured_at` thành hiện tại khi thiếu. Phiếu cũ có thể thành lần đo mới hôm nay. | Bắt người dùng xác nhận ngày giờ đo, hiển thị rõ nguồn ngày; MVP nhập tay, chưa tự OCR ngày sinh/tên/ngày đo. |
| OCR-06 | P1 | `OcrResult/OcrField` Core lỏng hơn OCR schema; probe nhận metric lạ và confidence ngoài miền. | Khóa tên field, version hỗ trợ, hữu hạn/range/confidence, raw evidence và tính nhất quán extracted/unresolved ở boundary. Payload sai → 502. |
| OCR-07 | P1 | `/health` có thể degraded + HTTP 200; Compose healthcheck không đọc body. `SETUP.md` chưa có runbook OCR. | Tách liveness/readiness; readiness kiểm đúng dependency cần cho mode đang bật; healthcheck kiểm readiness. Bổ sung hướng dẫn chạy/tắt OCR. |
| OCR-08 | P1 | Core timeout 100s, UI 110s, mỗi trang LLM tới 45s; hai trang còn cộng decode/Paddle. PDF decode chưa truyền timeout cho Poppler; lỗi trang sau làm mất kết quả trước. | Một budget tổng, timeout từng công đoạn, giữ kết quả từng trang đủ evidence; chặn ghi đè nếu trang còn lại chưa xử lý đầy đủ. |
| OCR-09 | P2 | UI `accept=image/*` rộng hơn server; chưa nhận PDF, chưa kiểm size/type tại client. Có lời mời kéo thả nhưng không có drop handlers. Blob URL chưa revoke; có thể đổi file trong lúc request cũ chạy. | Chọn whitelist rõ; sửa lời hướng dẫn hoặc làm drop thật; hủy/bỏ response cũ; cleanup preview/timer, trạng thái scan/save hữu hạn. |
| OCR-10 | P2 | `paddle.py` có bbox/score nhưng bị mất sau format; lọc thấp confidence không thành warning. `layout.py` cắt 4000 ký tự im lặng, gap cố định 12px. | Giữ token/line có ID và metadata; báo vùng bị bỏ/cắt, ưu tiên vùng chỉ số; điều chỉnh grouping theo kích thước chữ bằng fixture. |
| OCR-11 | P2 | Default Core standalone là `ocr-api`, Compose hiện dùng `ocr-paddle-api`; README P2 còn mô tả tên cũ. Một số setting `.env.example` chưa được truyền qua Compose. | Thống nhất URL/name theo Compose hiện tại, truyền setting tường minh, contract test cấu hình. Đây là drift ở fallback/tài liệu; Compose Core đã dùng URL đúng. |
| OCR-12 | P2 | Không cấu hình internal key thì OCR cho qua. Liveness hiện có thể khởi tạo engine/tải model; dependency rộng và chưa có build/inference thật trong lượt này. | Khi bật OCR qua network dùng key hai đầu; kiểm trạng thái cấu hình không in key. Xác minh image/cache/model và warmup có kiểm soát, không tải model trong liveness. |

## 4. Giới hạn MVP và hợp đồng cần giữ

- Một lần upload → một bản nháp → người dùng xác nhận → lưu một lần đo của owner hiện tại.
- Giữ 7 field: `height_cm`, `weight_kg`, `smm_kg`, `bfm_kg`, `pbf_percent`, `visceral_fat_level`, `body_water_l`. Không trộn Visceral Fat Area (cm²) với Visceral Fat Level.
- Bắt đầu với JPG/PNG/WebP, một phiếu rõ. PDF chỉ bật trong UI khi có test Poppler/giới hạn tài nguyên và kiểm thử thật; không quảng bá hỗ trợ PDF nếu chưa đạt.
- Giữ service/package `ocr-paddle-services` / `inbody_ocr`, không đổi namespace cùng lúc sửa hành vi.
- Không thêm Agent OCR, queue/worker mới, object storage, bảng upload/session mới hay dịch vụ OCR cloud chỉ để phục vụ MVP.
- Không lưu file gốc hoặc raw OCR toàn trang mặc định; dữ liệu xem trước/evidence chỉ nằm trong phiên review, không đưa vào localStorage/log/Qdrant. Measurement vẫn lưu ở PostgreSQL theo contract hiện có.
- `confirmed_by_user` nghĩa là người dùng đã xác nhận, không có nghĩa số được máy xác minh là đúng trên ảnh. Không trình bày nó như chứng nhận tự động.
- Score Paddle là điểm recognition của token, không phải xác suất field đúng. Chưa hiệu chuẩn thì giữ field `confidence=null`; có thể thêm `recognition_score` và trạng thái review với nhãn chính xác.
- OCR luôn trả `needs_confirmation`; không tự gọi tư vấn, không tự lưu measurement. Auth/consent/ownership và urgent fast-path giữ nguyên.

Contract nâng cấp: giữ envelope hiện có; thêm evidence có giới hạn vào từng field, ví dụ `evidence={page_number,line_ids,bbox,text,recognition_score}`. ID, bbox và text do engine/parser tạo; LLM chỉ tham chiếu ID, không tự cung cấp evidence authoritative. Tăng `parser_version`, thêm version mới vào schema service/Core/frontend cùng một đợt; test version cũ trong thời gian rollout. Không mở rộng `shared` thành nơi chứa engine/SDK hoặc preprocessing.

Không cần nhét raw evidence vào measurement schema ngay. Nếu về sau cần truy nguyên sau khi đóng trình duyệt, đó là hạng mục persistence riêng có consent/retention/migration, không dùng trường `notes` để lách thiết kế.

## 5. Các đợt triển khai

### Đợt 1 — Khóa baseline, dữ liệu mẫu và đường chạy

**File:** OCR tests/config/Compose/README, Core gateway tests, `SETUP.md`.

1. Chuyển các probe ở mục 2 thành regression thể hiện hành vi mong muốn; chúng phải thất bại trước sửa. Giữ nguyên test hiện tại.
2. Thêm fixture token/bbox tổng hợp không PII: số bịa, target/normal range, nhầm cột, nhãn tiếng Anh/Việt, dấu phẩy, nhầm đơn vị, số trùng, trang xung đột, chữ mờ và cắt context.
3. Lập tập đánh giá riêng bằng phiếu được phép sử dụng, đã ẩn thông tin nhận diện. Không dùng ảnh cá nhân có sẵn trong workspace nếu chưa rõ quyền. Ghi template, biến thể, expected value/unit/evidence và trường thực sự có trên phiếu.
4. Kiểm thử image Python 3.10 với dependency đã khai báo, không dùng PaddleOCR 3.x của host làm bằng chứng cho API 2.x. Sau lần build/inference thành công mới ghi lock/constraints tương ứng; chưa nâng major engine trong đợt này.
5. Thống nhất service URL/default/env passthrough; bổ sung liveness/readiness và key khi bật feature. Chưa bật upload cho người dùng ở bước baseline.

**Đạt khi:** lỗi có regression tái hiện, fixture không có PII, clean image import/engine smoke được ghi riêng; tài liệu phân biệt source/test/runtime. Thiếu phiếu thật chỉ chặn kết luận accuracy, không chặn sửa logic độc lập.

### Đợt 2 — Parser có evidence, LLM chọn ứng viên có kiểm soát

**File:** OCR `clients/paddle.py`, `imaging/{preprocess,layout}.py`, `inbody/{extractor,prompts,schemas}.py`; thêm `inbody/parser.py` nếu cần tách rule thuần.

1. Tạo line/token ID ổn định trong một request, page, bbox và kích thước ảnh sau chuẩn hóa; giữ hệ tọa độ để UI vẽ đúng vị trí. Không dùng hash ảnh làm định danh toàn cục của dữ liệu cá nhân.
2. Parse cặp nhãn–số–đơn vị theo vùng của template được hỗ trợ; loại target/range/history và nhầm unit bằng rule có fixture. Không viết parser “phổ quát” nếu chỉ có một mẫu đã đánh giá.
3. Candidate rõ ràng trả bằng deterministic parser; gọi LLM khi cần chọn giữa candidate hoặc thiếu liên kết nhãn. LLM không được tạo số ngoài candidate. Nếu không có evidence đủ để gán field, trả unresolved và cho nhập tay.
4. Validate line tồn tại, đúng trang/vùng/nhãn/unit, số hữu hạn và đúng range. `raw_text` được lấy lại từ evidence thật. Chỉ tìm substring của số trong toàn trang là chưa đủ.
5. Giữ rule conflict đa trang, bổ sung conflict trong cùng trang. Khi có trang lỗi, trả warning “chưa kiểm tra đủ trang”; không biến kết quả còn lại thành kết quả đầy đủ hoặc tự trộn hai phiếu.
6. Phát hiện cắt context và candidate score thấp; không dựng confidence giả. LLM lỗi nhưng parser có evidence rõ thì giữ partial; không có gì đọc được thì bản nháp rỗng kèm hướng dẫn nhập tay.

**Đạt khi:** số bịa/nhầm target/range/unit bị loại ở toàn bộ fixture; mỗi field được chấp nhận truy ngược được evidence; deterministic case không gọi LLM (mock LLM thành hàm gây lỗi).

### Đợt 3 — Contract Core và màn hình đối chiếu tới lúc lưu

**File:** Core `api/inbody_ocr.py` + unit/contract tests; frontend `types/index.ts`, `lib/api/{ocr,measurements}.ts`, `components/inbody/{OcrScanner,InBodyDashboard}.tsx` + tests.

1. Core validate response OCR theo schema/version nghiêm ngặt; không tin field lạ, NaN/Infinity, confidence sai, page/evidence sai hoặc extracted/unresolved mâu thuẫn. Không dùng dữ liệu client để quyết định owner.
2. `uploadInBodyOcrFile` trả typed OCR result/draft giữ metadata; chuyển sang measurement payload ở bước xác nhận. Bảy field đều đi xuyên suốt; giữ giá trị 0 hợp lệ.
3. Review vẫn hiển thị ảnh và từng evidence/đơn vị/trang; thiếu hoặc nghi ngờ được đánh dấu bằng tiếng Việt. Cho sửa/xóa/nhập thêm, bao gồm body water; không tự điền số mẫu.
4. Có ngày giờ đo người dùng xác nhận; nếu gợi ý “hiện tại” phải ghi rõ, không giả là ngày đã đọc từ phiếu. BMI hiển thị là giá trị Core tính, phân biệt với số đọc được.
5. Bản nháp rỗng không báo thành công. Có ít nhất một metric hợp lệ và xác nhận chủ động mới cho lưu; không bắt đủ 7 nếu phiếu không có hoặc người dùng không biết.
6. Khóa nút lúc save, bỏ kết quả request của file cũ, revoke URL/clear timer trong cleanup/finally. Preview, scan và review phải cùng một file. Nút chuyển nhập tay phải thực sự được nối từ dashboard.
7. Lưu thành công mới chuyển màn hình; lỗi lưu giữ nguyên bản nháp, không báo đã lưu. Bấm đúp không phát hai request từ UI; không tuyên bố backend đã chống mọi retry trùng nếu chưa có idempotency server-side.

**Đạt khi:** component/transport tests chứng minh không mất evidence/warning/body_water/0; ngày không âm thầm thành hôm nay; kết quả cũ không ghi vào file mới; lỗi/rỗng không báo thành công; chưa confirm thì không gọi API lưu.

### Đợt 4 — Giới hạn file, lỗi từng công đoạn và timeout

**File:** OCR `config.py`, `imaging/preprocess.py`, `api/routes.py`, `clients/ollama.py`, extractor; Core gateway; frontend OCR transport.

1. Đồng bộ whitelist JPG/PNG/WebP/PDF, 10 MiB và giới hạn trang/pixel giữa các lớp; kiểm nội dung thực ở server. Client chỉ hỗ trợ UX, không thay validation server.
2. Truyền timeout cho `pdfinfo_from_bytes`/`convert_from_bytes`, xử lý PDF hỏng/mật khẩu/quá trang; kiểm soát raster size trước hoặc ngay trong render, không chỉ sau khi đã cấp phát toàn trang.
3. Chọn budget tổng từ benchmark CPU thực; mốc thử nghiệm ban đầu 80s service, 100s Core, 110s frontend. Hai trang phải chia budget còn lại thay vì mỗi trang tự được thêm 45s. Đây là cấu hình thử nghiệm, chưa là cam kết latency.
4. Requests timeout không phải hard deadline toàn pipeline; hủy fetch cũng không dừng thread Paddle. Ghi rõ giới hạn này. Nếu đo cho thấy Paddle có thể kẹt, cân nhắc một subprocess có timeout trong service hiện có; không thêm queue trước khi có bằng chứng cần.
5. Map lỗi đúng: file sai 400/413/422 theo policy thống nhất, dependency 502/503, timeout 504; partial có cảnh báo rõ. Nếu không có trang nào xử lý được do dependency hỏng thì trả lỗi dependency, không biến thành “không đọc được chữ”.
6. Không log ảnh/raw OCR/prompt/filename có PII; chỉ request ID, stage, duration, số trang/field và mã lỗi. Không retry tự động upload một cách không giới hạn.

**Đạt khi:** lỗi file/dependency/timeout có test, PDF bị giới hạn tài nguyên khi bật; UI kết thúc chờ với thông báo phù hợp và giữ đường nhập tay.

### Đợt 5 — Kiểm chứng thật và bật cho MVP

1. Trước mọi restart Core/Agent/embedding, kiểm job/process/lock, point count, collection/alias và manifest theo `AGENTS.md`; không động vào Qdrant/import để chạy OCR.
2. Validate Compose `--quiet`; build OCR/Core/frontend cần thiết. Ghi image ID, env feature đã bật/tắt (không ghi secret), phiên bản Paddle, thiết bị CPU/GPU và model cấu hình thực. Không restart Agent nếu không bị thay đổi.
3. Test qua HTTP thật: OCR liveness/readiness; Core auth/consent; upload ảnh; kết quả thiếu/xung đột; xác nhận → PostgreSQL → GET history sau reload. Test chưa confirm không sinh measurement; dữ liệu vẫn theo owner.
4. Browser: cùng ảnh ở upload/review, nhìn được evidence, sửa ít nhất một field, xác nhận ngày, lưu body_water và 0 nếu có; lỗi lưu không mất draft; chuyển nhập tay hoạt động.
5. Hồi quy Core–Agent/ownership/safety; lời chào, BMI 72kg/170cm, urgent, RAG và input âm 422 sau deploy. OCR không được thay đổi urgent fast-path.
6. Chạy tập đánh giá ở mục 6; chỉ bật `FEATURE_OCR_UPLOAD` khi các gate bắt buộc đạt. Nếu chưa có phiếu thật được phép dùng thì giữ tính năng thử nghiệm/tắt, không công bố accuracy.

**Rollback:** tắt feature, phục hồi image/config đã ghi nhận; measurement đã được người dùng xác nhận giữ nguyên, không xóa dữ liệu để rollback. Không tự down volume hoặc đổi alias.

## 6. Tiêu chí nghiệm thu và đo chất lượng

| Nhóm | Gate MVP |
|---|---|
| Grounding regression | 100% field chấp nhận trong fixture có line/bbox/nhãn/unit phù hợp; 0 field bịa, target/range hoặc sai unit được chấp nhận trong các ca đối kháng đã liệt kê. |
| User confirmation | Chưa bấm xác nhận: 0 measurement mới. Lỗi lưu: không thông báo thành công. Lưu xong đọc lại đúng owner, ngày, giá trị, source và confirmation. |
| Contract/file | Field lạ/payload sai bị chặn; file sai/quá lớn/quá trang và lỗi dependency có HTTP đúng; không expose raw lỗi nội bộ. |
| Tập ảnh thật | Mục tiêu ban đầu tối thiểu 20 phiếu được phép dùng, tách nhóm rõ/mờ/xoay/cắt và mẫu layout. Các biến thể cùng một phiếu phải cùng nhóm, không tính thành nhiều phiếu độc lập. Nếu chỉ có một template thì chỉ công bố hỗ trợ template đó. |
| Accuracy đề xuất | Trên nhóm ảnh rõ của template hỗ trợ: accepted-field precision ≥95%, recall các field thực sự nhìn thấy ≥90%. Báo cả số đúng/tổng, tolerance theo độ chia hiển thị (vd 0.1kg → ±0.05kg), theo từng field/template, và tỷ lệ cần sửa tay. Không dùng accuracy chung để che field hiếm bị sai. |
| Chất lượng với ảnh khó | Không ép đủ số; ưu tiên unresolved khi không chắc. Báo riêng precision/recall/empty/partial/manual-correction; không gộp vào nhóm ảnh rõ. |
| Tài nguyên/latency | Ghi CPU/GPU, RAM peak, cold/warm, thời gian decode/Paddle/LLM/tổng, timeout/error rate. Mục tiêu UX ảnh đơn warm ≤30s, chưa phải kết quả đã đạt; báo n và phân bố, không biến mẫu ít thành P95 ổn định. |
| Quyền riêng tư | Không lưu raw file/text theo mặc định, không index dữ liệu cá nhân, không log secret/health payload. Auth/consent/ownership regression đạt dù MVP chỉ có ít người dùng. |

Tính precision = số field chấp nhận đúng / số field chấp nhận; recall = số field trích xuất đúng / số field có thể đọc theo nhãn chuẩn. Báo coverage/unresolved cùng precision để tránh “đạt cao” bằng cách từ chối gần hết. Fixture giả lập không được dùng thay tập ảnh thật.

## 7. Checklist bàn giao

- [x] Đọc luồng service → gateway → UI → measurement, kiểm baseline và tái hiện lỗi trọng yếu.
- [x] Viết kế hoạch này, cập nhật roadmap index; chưa sửa code ứng dụng.
- [ ] Đợt 1: regression, fixture, clean-image baseline và runbook.
- [ ] Đợt 2: evidence/parser và giới hạn quyền LLM.
- [ ] Đợt 3: contract + review/lưu đầy đủ.
- [ ] Đợt 4: tài nguyên/file/timeout/degraded.
- [ ] Đợt 5: build/deploy, HTTP/browser/DB và đánh giá phiếu thật.

Mỗi đợt ghi source đổi, test đã chạy, image có build hay không, runtime có nhận code hay không và phần NOT_RUN. Cập nhật báo cáo mới khi kết quả thay đổi; không dùng số test pass làm chứng nhận OCR chính xác hoặc production-ready.

**Bước triển khai đầu tiên:** thêm regression cho số bịa và nhầm target, rồi sửa `_validated_field`/parser để bắt buộc evidence thật. Hai lỗi này đã tái hiện được và có thể sửa bằng fixture tổng hợp trong khi chờ tập phiếu được phép đánh giá.

## Tiến độ triển khai 2026-12-03

- Đã triển khai source các đợt 1–4: regression số bịa, parser có evidence, schema v2, review 7 field/ngày đo/xác nhận, timeout PDF, readiness và cấu hình key. Adapter LLM giữ lại nhưng không tham gia đường parser xác định hiện tại.
- Đợt 5: build/deploy Core/OCR/frontend, HTTP Paddle thật đọc 7/7 field trên một ảnh tổng hợp; xác nhận → PostgreSQL → GET và cách ly owner đạt. Không tự lưu trước xác nhận.
- Chưa có tối thiểu 20 phiếu thật được phép dùng; chưa đạt gate accuracy. Chức năng chỉ được bật thử nghiệm local, bắt buộc người dùng đối chiếu; không mở công khai. Browser E2E bị chặn bởi công cụ khởi tạo browser. Checklist lịch sử bên trên không phải tuyên bố mọi gate đã đạt.
