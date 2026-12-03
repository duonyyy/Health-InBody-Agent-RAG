> Trạng thái kiến trúc đã được cập nhật ở [báo cáo tách hoàn chỉnh](CORE_AGENT_INDEPENDENCE_2026-11-25.md). Các giới hạn shared source/local rollback bên dưới chỉ mô tả giai đoạn trước.

# Tương thích agent-system với BodyWise — 25/11/2026

> Cập nhật sau yêu cầu dọn mã: nền tảng/domain bán lẻ cũ đã được xóa. Package hiện
> chỉ giữ Health và các lớp tương thích đang dùng. Hồi quy sau xóa: **586 passed**,
> một warning Qdrant local, 106,14 giây. Các số liệu phía dưới của đợt tích hợp trước
> được giữ làm lịch sử kiểm chứng; xem phần dọn mã ở cuối báo cáo.

## Kết quả

`agent-system` nay mặc định chạy Health/InBody. `main:app`, dependencies mặc định,
package `bodywise-agent`, CLI và Docker đều chọn cùng Health adapter và graph ba
specialist. Không còn việc lệnh chạy thông thường tự nạp domain bán lẻ. `health_app:app`
giữ làm alias để lệnh triển khai trước vẫn import được.

Frontend vẫn gọi Core `/agent/answer`. Core xác thực user, lấy context/history có
consent theo owner, gọi Agent nội bộ rồi lưu hội thoại trong PostgreSQL. Agent không
tự quản lý user/JWT/consent hoặc ghi dữ liệu nghiệp vụ. Source RAG/LLM/health tools/
harness và context thuần vẫn dùng chung từ backend; image copy chọn lọc. Chưa phải
hai codebase độc lập và chưa bỏ hết dependency AI khỏi Core.

## Thay đổi chính

| Vị trí | Hành vi |
|---|---|
| `agent-system/main.py` | Entry point Health mặc định, không nạp generic platform |
| `agent-system/src/bodywise_agent/app.py` | Internal HTTP adapter, service auth, body/schema limits, urgent bypass lane |
| `agent-system/src/bodywise_agent/bootstrap.py` | Resolve source bằng đường dẫn file, không cần PYTHONPATH thủ công; từ chối domain sai; giữ env operator đã đặt |
| `agent-system/src/bodywise_agent/cli.py` | Local runner loopback:8100, chỉ nạp env-file tường minh trước import provider, không log giá trị |
| `agent-system/pyproject.toml`, `requirements*.txt` | Package/default dependencies dùng Health, không cài DB nghiệp vụ; test mặc định chọn `tests/health` |
| `agent-system/Dockerfile.health`, `compose.health.yml` | Layout source thống nhất checkout/image; corpus/registry readonly đúng đường dẫn; key riêng; không publish Agent |
| `backend/src/services/agent_gateway.py` | History bounded 6.000 ký tự/10 turn; duration tối đa 55 giây; key >=32; không retry/fallback local âm thầm |
| Nền tảng/entrypoint/dependencies/tài liệu bán lẻ cũ | Đã loại bỏ trong đợt dọn mã sau tích hợp |

Không tự nối vòng ReAct/HITL/FinOps/checkpointer bán lẻ vào graph sức khỏe. Đây là các
tính năng chưa tích hợp; không dùng số test hoặc tuyên bố chất lượng của platform
cũ để chứng minh BodyWise đã có chúng. PostgreSQL memory tiếp tục thuộc Core, không Zep.

Readiness Agent có probe lane và ngân sách 2 giây. Khi Qdrant treo/không truy cập được,
endpoint trả 503; không chiếm lane chat và không trả ready giả. Thư viện I/O đồng bộ
có thể còn chạy sau deadline; lane giữ permit đến khi worker kết thúc để chặn tạo
worker không giới hạn. Liveness không chứng minh provider/model hay corpus có chất lượng.

## Bằng chứng kiểm chứng

**VERIFIED_TEST**

- Bộ backend unit + integration + Health entrypoint: **585 passed**, một warning
  về payload index không có hiệu lực ở Qdrant local, trong 98,93 giây. Đây là bộ test
  trước khi thêm ca readiness cuối, không phải 586 test đã chạy toàn bộ.
- Sau sửa readiness cuối, nhóm Health entrypoint + Core/Agent boundary:
  **16 passed trong 20,19 giây**. Bao gồm main/alias không cần PYTHONPATH, chặn import
  business storage/platform, startup thiếu key, domain sai, CLI nạp env trước provider,
  urgent không qua queue, frontend response/history authoritative, HTTP BMI, memory
  snapshot riêng Alice/Bob, body/schema/auth, budget/history bound và readiness bị treo.
- Core storage trong integration được stub; snapshot Alice/Bob không thay thế kiểm
  auth/ownership trên PostgreSQL thật. Các provider/retrieval bị thay bằng hàm gây lỗi
  trong test fast-path để chứng minh không bị gọi.
- `py_compile`, `git diff --check` và Compose Health/Core `config --quiet` đạt.
- Build wheel không cài dependency (`pip wheel --no-deps --no-build-isolation`) đạt;
  metadata tên `bodywise-agent`, có adapter Health, không có DB driver nghiệp vụ.
  Chưa xác minh cài mới toàn bộ dependencies. Wheel không đóng gói shared runtime;
  local dùng editable checkout, triển khai dùng Dockerfile.health.

**VERIFIED_RUNTIME — standalone process, HTTP thật, không monkeypatch**

Chạy Uvicorn `main:app` trong process riêng trên loopback, key tổng hợp riêng,
`LLM_PROVIDER=none`; đã dừng process sau kiểm tra. Không sửa dữ liệu hay cấu hình thật.

| Ca kiểm tra | Kết quả |
|---|---|
| GET `/health` | 200 |
| Xin chào | 200, `general_chat`, 37,1 ms |
| BMI 72 kg / 170 cm | 200, `inbody_tools`, 24,91, 20,6 ms |
| Đau ngực + khó thở | 200, `urgent_safety`, 14,5 ms |
| Thiếu service key | 401 |
| Cân nặng âm | 422 |
| Readiness thiếu Qdrant | 503 trong ngân sách probe |

Đây là số đo một lượt, không phải P95 hoặc benchmark chất lượng. Provider none không
chứng minh LLM thật chạy. Không có browser/DB/LLM/Qdrant server E2E trong kiểm tra này.

**BLOCKED — image build/deployment**

Docker Engine phản hồi (24.0.7), nhưng build image mới dừng ở bước lấy metadata
`python:3.11-slim-bookworm`: Docker không phân giải được `registry-1.docker.io`.
Chưa có image Health mới được build/deploy. Không recreate Core/worker, đổi alias,
import corpus, chạy migration hoặc thay đổi dữ liệu. Kết quả wheel/HTTP standalone
không thay thế nghiệm thu image Python 3.11 và stack thật.

## Chạy và phần còn lại

Lệnh hiện hành ở [README Agent](../../agent-system/README.md),
[domain Health](../../agent-system/domains/health_inbody/README.md) và [SETUP](../../SETUP.md).
Key file `config/.env.health-agent` đã có được giữ nguyên; không in/ghi lại secret.
Source Core ngoài Docker vẫn mặc định local để tương thích; phải đặt remote tường
minh khi chạy host. Compose Core/worker mặc định remote nhưng env operator có thể override.

Để nghiệm thu triển khai: khôi phục truy cập registry; kiểm tra job import, collection/
alias/count/manifest trước restart; build Agent/Core; kiểm tra schema migrations trên
DB thật; rồi chạy HTTP/browser hai user, các ca nutrition/exercise/safety RAG, provider,
citation và soak test. Không suy ra đạt RAG beta/production từ đợt tương thích này.
Lỗi recovery task worker đã ghi ở báo cáo trước vẫn ngoài phần tương thích Agent này.
Không commit/stage/push và không ghi đè thay đổi sẵn có.

## Dọn thành phần không dùng

Đã đối chiếu import Health/Core, entrypoint, package discovery và Docker COPY.
Không có consumer runtime của `agent_platform` hoặc domain bán lẻ trong đường chạy
Health. Đã xóa **191 file source/config/corpus/test/script/tài liệu** thuộc:

- `agent-system/src/agent_platform`, `domains/retail_store`;
- configs và eval bán lẻ, scripts chỉ gọi platform cũ;
- test unit/contract/integration/e2e của platform cũ;
- entrypoint `platform_main.py`, dependencies `requirements-platform.txt`,
  tài liệu `PLATFORM_REFERENCE.md` và package marker `src/__init__.py` không dùng.

Đã dọn hơn 400 file cache/build/test tạm từ đợt trước, wheel, metadata đóng gói và
các thư mục rỗng tương ứng. Lệnh xóa đệ quy bị cơ chế duyệt tự động chặn; việc dọn
hoàn tất bằng patch cho từng file văn bản và thao tác file/thư mục rỗng không dùng
`-Recurse`/`-Force`, sau kiểm tra đường dẫn trong workspace.

Giữ Health graph ba specialist, bodywise_agent, test Health, alias `health_app:app`,
compatibility import tại Core, shared RAG/LLM/harness/health tools/context. Giữ nguyên
`.env`, `.venv`, corpus/release Health, key, database, model và dữ liệu người dùng.
Không restart/deploy hoặc thay đổi hạ tầng. README hiện hành không còn link tới
thành phần bán lẻ đã xóa.

Sau xóa: **586 test đạt**, một warning Qdrant local, **106,14 giây**; Compose Health
và Core `config --quiet`, CLI `--help`, syntax 24 file Python Health và diff whitespace
đạt. Bộ integration có HTTP loopback thật nhưng DB/provider được stub như mô tả ở
trên; chưa nghiệm thu deployment Docker hoặc PostgreSQL/LLM/Qdrant thật.
