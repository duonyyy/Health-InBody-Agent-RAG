# InBody OCR MVP

Dịch vụ nội bộ nhận ảnh, trả bản nháp có bằng chứng theo dòng PaddleOCR. Core kiểm auth/consent, frontend đối chiếu trước khi lưu measurement. Không tự tư vấn, không lưu ảnh hoặc index dữ liệu cá nhân.

## Luồng đang hoạt động

`prepare_upload_images → PaddleOCR CPU → parser nhãn/số/đơn vị → evidence → needs_confirmation`.

Parser chỉ nhận cặp nhãn và số cùng dòng hoặc ô liền bên phải, đúng đơn vị và range. Target/ideal/normal range/history và giá trị mâu thuẫn bị bỏ; phần thiếu trả unresolved. Bảy field: chiều cao, cân nặng, SMM, BFM, PBF, visceral fat level, total body water. Confidence field chưa hiệu chuẩn luôn null; recognition_score là điểm đọc chữ, không phải xác suất chỉ số đúng.

Adapter Ollama và prompt cũ được giữ để nghiên cứu template tiếp theo. Chúng không được phép tạo evidence hoặc ghi đè số trong đường parser hiện tại; mẫu rõ không gọi LLM. Chưa đánh giá trên tập phiếu thật nên không công bố accuracy hoặc hỗ trợ mọi layout.

## Chạy local bằng Docker

Từ root, tạo file `config/.env.ocr` đã được gitignore, đặt `FEATURE_OCR_UPLOAD=true` và `OCR_SERVICE_API_KEY` ngẫu nhiên đủ mạnh. Không in/commit key. Core và OCR dùng cùng file này; giữ INTERNAL_SERVICE_KEY trống hoặc đồng bộ hai đầu nếu đã cấu hình.

```powershell
docker compose --env-file config/.env.ocr -f ocr-paddle-services/compose.yaml config --quiet
docker compose --env-file config/.env.ocr -f ocr-paddle-services/compose.yaml up -d --build
docker compose -p backend --env-file api-core/.env --env-file config/.env.health-agent --env-file config/.env.ocr -f api-core/docker-compose.yml up -d --build
```

Network `internal-network` phải tồn tại theo SETUP. Core gọi `http://ocr-paddle-api:18100`; frontend chỉ gọi Core. Dịch vụ bind host loopback 18100. Trước restart làm kiểm tra import/collection/alias/manifest theo AGENTS. Không chạy hai build nặng đồng thời khi ổ đĩa ít trống.

- `GET /health`: liveness, không khởi tạo model.
- `GET /ready`: Paddle ready + cấu hình key; thiếu trả 503, không cần Ollama.
- `POST /ocr/inbody`: multipart file, internal key; `needs_confirmation` kể cả bản nháp thiếu trường. V2 thêm evidence line_ids, bbox chuẩn hóa [0..1], text và recognition_score.
- Ảnh JPG/PNG/WebP ≤10 MiB, ≤20 triệu pixel, chuẩn hóa EXIF và cạnh dài ≤1800px.
- PDF mặc định tắt (`OCR_ENABLE_PDF=false`). Khi bật: tối đa 2 trang, Poppler timeout 15s, render giới hạn cạnh dài. UI hiện chỉ nhận ảnh.
- Một phiếu mỗi process tại một thời điểm; bận trả 429. Tổng budget 80s kiểm giữa các trang; không coi đây là hard kill cho native Paddle đang chạy. Core timeout 100s, frontend 110s.
- Tải model lần đầu cần network và có thể lâu; cache nằm trong home user ocr của container. Không xóa model như artifact thử nghiệm.

## Test

```powershell
cd ocr-paddle-services
python -m pip install -c constraints-py310.txt -e '.[test]'
python -B -m pytest -q -p no:cacheprovider
```

Image dùng Python 3.10/PaddleOCR 2.x/NumPy 1.x; constraints giữ các bản cv2 tương thích, không dùng môi trường host PaddleOCR 3.x để chứng minh engine image hoạt động.

Tắt tính năng bằng `FEATURE_OCR_UPLOAD=false` rồi recreate Core có kiểm soát. Không xóa measurement đã xác nhận, volume, corpus hoặc model khi rollback.
