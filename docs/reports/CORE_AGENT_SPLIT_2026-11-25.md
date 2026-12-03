> Trạng thái kiến trúc đã được cập nhật ở [báo cáo tách hoàn chỉnh](CORE_AGENT_INDEPENDENCE_2026-11-25.md). Các giới hạn shared source/local rollback bên dưới chỉ mô tả giai đoạn trước.

# Tách Core API và Health Agent — 25/11/2026

> Đây là kết quả đợt tách source ban đầu. Đợt tiếp theo đưa Health thành mặc định
> của `main:app` và chuẩn hóa package/config: xem [báo cáo tương thích](HEALTH_AGENT_COMPATIBILITY_2026-11-25.md).

## Kết quả source

Frontend giữ `/agent/answer`. Core xác thực user, nạp profile/consent/history theo owner,
gửi snapshot qua HTTP nội bộ đến Health Agent, map response như cũ và lưu hội thoại.
Urgent vẫn đi fast-path ngay trong Core, không phụ thuộc Agent, LLM, retrieval hoặc DB.
Không có fallback âm thầm từ remote sang local; dependency lỗi trả degraded có safety action.

20 file Python của graph và ba specialist được chuyển nguyên nội dung từ
`backend/src/agents` sang `agent-system/domains/health_inbody/agents` (đã đối chiếu nội dung
với HEAD trước sửa). Backend giữ compatibility package; image có runtime để urgent/local
rollback. Các module RAG/LLM/harness/tools và context thuần còn là source dependency chung,
được image Agent copy chọn lọc. Agent không có API Core, jobs, persistence/models hay
memory/store trong image, không nhận DATABASE_URL hoặc JWT_SIGNING_KEY từ Compose.

Entrypoint Health là `health_app:app`, không phải `main:app` RetailMind. Không chạy workflow
bán lẻ hoặc auth Core API bán lẻ. Chưa chuyển Health sang generic EnterpriseAgent/ReAct/HITL;
giữ graph y tế đã có kiểm thử để bảo toàn fast-path và evidence policy.

## Thay đổi và ranh giới

- `backend/src/services/agent_gateway.py`: HTTP client không retry, deadline duration qua
  process, không forward JWT, kiểm shape response tối thiểu và degraded reason không lộ upstream.
- `backend/src/memory/chat.py`: chọn remote/local; context/history chỉ do server tạo;
  Core lưu response và memory proposals. Mode Compose mặc định remote, source host giữ local
  cho tương thích. `.env` operator có thể override.
- `agent-system/health_app.py`: endpoint nội bộ có shared key, schema giới hạn, body thực
  128 KiB, lane/concurrency/deadline hiện có; readiness kiểm corpus binding.
- Dockerfile/Compose riêng Health: Python 3.11, 1 worker, network nội bộ, read-only registry
  và release artifact, non-root. Dockerfile Core đổi build context sang repo root để đóng gói
  source agent đã chuyển. Dockerfile-specific ignore loại secrets/weights/data khỏi context.
- Core readiness remote probe Agent. Key riêng được tạo bởi script
  `scripts/prepare_health_agent.py` vào `config/.env.health-agent`, không đọc/in secret,
  không ghi đè nếu tồn tại; `git check-ignore` xác nhận file bị bỏ qua.
- Hướng dẫn chạy/rollback trong `agent-system/domains/health_inbody/README.md` và SETUP.

Shared key chỉ dành network tin cậy. Nếu tách host cần TLS/mTLS và network policy, không
publish internal endpoint ra internet. Context request là dữ liệu sức khỏe, không ghi log body.
Không đưa secret vào frontend hoặc build args. Liveness không chứng minh model đã load.

## Bằng chứng

- Full unit + integration sau chuyển source/transport: **575 passed**, 1 warning Qdrant local.
- Sau bổ sung hai ca boundary: file `test_core_agent_boundary.py` đạt **7/7**: Core→Agent
  loopback HTTP với graph BMI thật, urgent không gọi Agent/DB, auth và size/schema,
  dependency degrade có safety, contract frontend và history server, subprocess chặn
  import business storage/auth. Graph fast-path mock provider/retrieval thành hàm gây lỗi.
  Core DB được stub; chưa phải PostgreSQL/browser/LLM runtime.
- Compose Core và Health `config --quiet` đạt với key nội bộ riêng; py_compile đạt.
- Nội dung 20 file Python được chuyển khớp HEAD (chuẩn hóa line ending để đối chiếu).

Docker daemon không khả dụng cả sau thử khởi động Docker Desktop; chưa build image,
deploy, áp dụng migration, test alias/corpus hoặc browser E2E. Không restart dịch vụ đang
phục vụ, không thay alias, import, migration hay dữ liệu thật. Container chưa nhận code mới.
Không kết luận hệ thống đạt RAG beta hoặc production readiness.

## Triển khai kế tiếp

Khi Docker hoạt động: kiểm tra job import/count/status/manifest trước mọi restart;
xác minh migration refresh-token và chat-task trên PostgreSQL; kiểm tra snapshot/alias/release
thực tế; build Agent rồi recreate Core/worker bằng cùng file key. HTTP smoke và browser
hai user phải được thực hiện trên dữ liệu cô lập. Những thay đổi fix trước trong worktree
được giữ nguyên, chưa commit/stage/push. Hạn chế recovery task worker đã nêu ở báo cáo
hiện trạng vẫn còn; việc tách Agent không tự khắc phục task chết giữa chừng.
