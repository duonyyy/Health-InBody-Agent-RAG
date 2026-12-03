# Kiến trúc BodyWise hiện hành

Đối chiếu source ngày 02/12/2026. Trạng thái kiểm chứng xem báo cáo cải tạo;
mô tả source không tự chứng minh runtime đã triển khai.

## Ranh giới thực thi

Core (`bodywise_core`) là API công khai duy nhất. Frontend không gọi Agent trực tiếp.
Core kiểm auth/owner, validation và deterministic urgent trước DB/queue/remote.
Chat thường lấy history/snapshot hợp lệ rồi gọi Agent nội bộ bằng service key.
Celery dùng cùng luồng chat; tên message `jobs.tasks.llm_handle_message` và
`jobs.tasks.purge_memory` giữ ổn định qua đổi namespace.

Agent (`bodywise_agent.app:app`, CLI `bodywise-agent`) kiểm service auth,
precheck urgent trước bounded chat lane, rồi chạy graph và tool/LLM/RAG.
Ba specialist công khai là InBodyAgent, LifestyleAgent và KnowledgeAgent.
Các capability dinh dưỡng/tập luyện/web và harness vẫn được giữ trong Agent.

```mermaid
flowchart LR
    FE[Frontend] --> CORE[Core API: auth và safety]
    CORE --> DB[(PostgreSQL)]
    CORE --> QUEUE[Valkey / Celery]
    QUEUE --> AG[Agent HTTP]
    CORE --> AG
    AG --> GRAPH[Graph / harness / tools]
    GRAPH --> LLM[LLM provider]
    GRAPH --> RAG[RAG: dense và BM25]
    RAG --> QD[(Qdrant alias)]
    RAG --> EMB[Embedding service]
    PIPE[Offline pipeline / importer] --> STAGE[(Staging collection)]
```

## Quyền sở hữu dữ liệu

Core sở hữu user, consent, measurements, conversation/task và fact persistence.
Snapshot chỉ chứa dữ liệu đúng owner, còn hạn và được phép xử lý. Agent không import
Core/SQLAlchemy hay kết nối DB nghiệp vụ. Agent chọn/dựng memory context và gửi tối đa
3 `memory_candidates` dạng `kind`/`text`. Core gắn source từ turn vừa lưu, kiểm lại
consent và trích đoạn, lưu batch atomic ở trạng thái pending; người dùng xác nhận.
Thông tin cá nhân không trở thành chứng cứ y khoa hoặc tài liệu corpus.

Shared là thư viện được cài trong từng process, không phải dịch vụ chia sẻ RAM.
`contracts/` không chứa cấu hình provider; `safety/` không thực hiện I/O;
`runtime/` chứa bounded lane/deadline/HTTP/cache primitives. Policy và vòng đời
resource thuộc dịch vụ. Chỉ gửi duration còn lại qua HTTP, không gửi monotonic clock.

## Corpus và cấu hình

Import/indexing thuộc Agent; pipeline chỉ chuẩn hóa offline và dùng admission của Agent.
Mọi writer phải qua staging gate, cùng write lease, fingerprint và receipt.
Giữ physical collection có version, alias blue/green, manifest và BM25 cùng release.
Không ghi serving corpus trong smoke hoặc sửa threshold để vượt medical review gate.

Model/provider/device/dimension lấy từ cấu hình release và env. Không coi model
BGE-M3 hoặc E5 trong tài liệu cũ là cấu hình runtime hiện tại. Registry thiếu review
phải tiếp tục trả insufficient evidence cho câu hỏi y khoa có yêu cầu review.

OCR là dịch vụ riêng qua feature flag; không đưa OCR vào graph để đồng đều thư mục.
Frontend `lib/api/client.ts` giữ transport/token/refresh; module API còn lại theo
chức năng. Dữ liệu mẫu chỉ xuất hiện khi bật demo tường minh ở development.

## Hướng dẫn

[SETUP](../SETUP.md) là runbook, [roadmap](implementation-roadmap/README.md) là quality gate,
[báo cáo](reports/PROJECT_REHABILITATION_2026-12-02.md) phân biệt source/test/image/runtime.
`ARCH.MD` và báo cáo có ngày trước đây được giữ như lịch sử, không phải lệnh khởi chạy hiện hành.
