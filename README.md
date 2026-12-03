# BodyWise — Health/InBody Agent RAG

Trợ lý tiếng Việt giải thích chỉ số InBody, dinh dưỡng và vận động ở mức tham khảo.
Hệ thống dùng công cụ tính toán, truy xuất corpus và LLM; không chẩn đoán hoặc kê đơn.
Đây là MVP/beta đang kiểm chứng, chưa phải production-ready.

## Bản đồ dự án

| Component | Source | Trách nhiệm |
|---|---|---|
| [Core API](api-core/README.md) | `api-core/src/bodywise_core/` | Auth, owner/consent, hồ sơ, chat history, PostgreSQL, Celery và HTTP gateway |
| [Agent](agent-system/README.md) | `agent-system/src/bodywise_agent/` | Graph ba specialist, harness, memory reasoning, LLM, RAG, tools, web và import staging |
| [Shared](shared/README.md) | `shared/src/bodywise_shared/` | Contracts, safety thuần, bounded runtime primitives |
| [Frontend](frontend/README.md) | `frontend/src/` | Next.js; chỉ gọi Core API |
| [Pipeline](data-pipeline/README.md) | `data-pipeline/src/data_pipeline/` | Xử lý corpus offline, BM25 và Qdrant staging |
| [Infra](infra/README.md) | `infra/` | PostgreSQL, Qdrant, Valkey, embedding và migration |
| OCR | `ocr-paddle-services/` | OCR độc lập qua Core gateway |

```text
Frontend → Core API → Agent HTTP → graph / tools / LLM / RAG
                ↕                       ↕
         PostgreSQL, Celery       Qdrant, BM25, embedding
```

Core dùng package `bodywise_core`; Agent dùng `bodywise_agent`. Không có đường
chạy graph local trong Core. Urgent được chặn trước DB/queue/Agent HTTP và kiểm
lại tại Agent trước hàng đợi xử lý. Provider/model lấy từ env.

Core giữ dữ liệu và quyền truy cập memory. Agent nhận snapshot được phép dùng,
chọn ngữ cảnh và đề xuất sở thích; Core kiểm lại nguồn/consent và chỉ lưu `pending`.
Người dùng xác nhận trước khi fact được sử dụng. Không dùng Zep.

## Chạy và kiểm chứng

[SETUP.md](SETUP.md) là runbook khởi chạy. Đọc preflight job/corpus trước recreate;
không đổi Docker project name hoặc xóa volume để xử lý lỗi đường dẫn.

- [Kiến trúc hiện hành](docs/architecture.md).
- [Kế hoạch cải tạo và tiến độ](docs/implementation-roadmap/13-project-rehabilitation-plan-2026-11-25.md).
- [Quality gate](docs/implementation-roadmap/README.md).
- [Báo cáo cải tạo 02/12/2026](docs/reports/PROJECT_REHABILITATION_2026-12-02.md).
- [Danh mục tài liệu](docs/README.md).

Phân biệt source đã sửa, test trong process, image đã build và runtime HTTP đã nhận
code mới. Kết quả retrieval/citation tự chấm hoặc một lượt smoke không chứng minh
Recall@5, citation precision, P95 hoặc chất lượng y khoa.
