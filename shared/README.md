# BodyWise shared

Thư viện Python được cài riêng trong Core và Agent; không phải một dịch vụ hoặc
kho state dùng chung. Cấu hình nghiệp vụ, DB, provider và graph thuộc component sở hữu.

| Module | Trách nhiệm và consumer |
|---|---|
| `contracts/` | DTO JSON và metadata công khai qua Core–Agent |
| `safety/` | Precheck y tế, urgent, validation, trust thuần; Core và Agent dùng cùng quy tắc |
| `runtime/` | Deadline, bounded lane, kết nối cache và HTTP pool trong từng process |
| `history.py` | Giới hạn history trước khi truyền qua HTTP |
| `batch_limits.py` | Cùng giới hạn batch tại hai boundary nhập corpus |
| `logging.py` | Helper logging; từng app tự thiết lập và đóng resource |

Không import Core, Agent, FastAPI, SQLAlchemy, Qdrant hoặc SDK LLM từ shared.
Import contract/safety không được mở kết nối hoặc khởi tạo thread pool.
TTL, cache key, rate limit và tên lane thuộc owner; runtime primitive không tự đặt
chính sách nghiệp vụ. Monotonic deadline không được truyền giữa hai process;
gateway chỉ truyền thời lượng còn lại.

Từ repo root trong môi trường Core hoặc Agent:

```powershell
python -m pip install -e './shared[dev]'
python -m pytest shared/tests -q -p no:cacheprovider
```

Xem [SETUP](../SETUP.md) và [kế hoạch cải tạo](../docs/implementation-roadmap/13-project-rehabilitation-plan-2026-11-25.md).
