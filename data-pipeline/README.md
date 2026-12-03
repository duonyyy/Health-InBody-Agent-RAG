# BodyWise data pipeline

Xử lý corpus offline: đọc nguồn → làm sạch → chunk → snapshot BM25 → staging Qdrant → kiểm chứng release.
Core API không cài pipeline. Pipeline dùng admission/provenance của Agent; không có bản ghi corpus riêng vượt safety gate.

```text
src/data_pipeline/
  cli.py          # CLI điều phối các stage
  config.py       # Paths và cấu hình
  ingestion/      # Đọc nguồn
  extractors/     # PDF
  processors/     # Làm sạch, provenance và lifecycle bridge
  chunkers/       # Markdown/table/parent-child
  embedder/       # Client embedding
  indexers/       # BM25 và Qdrant staging
run_pipeline.py   # Alias CLI tại repository
pyproject.toml    # Package bodywise-data-pipeline, namespace data_pipeline
```

Từ repo root, Python 3.11 trong môi trường offline riêng:

```powershell
python -m pip install -e ./shared -e ./agent-system -e './data-pipeline[dev]'
python data-pipeline/run_pipeline.py --help
python -m data_pipeline.cli --help
python -m pytest data-pipeline/tests -q -p no:cacheprovider
```

Cài bằng wheel phải đặt `DATA_PIPELINE_ROOT` tới thư mục dữ liệu đã tồn tại; CLI từ chối làm việc nếu thiếu. Checkout hiện tại giữ default `data-pipeline/dataset/`. Không di chuyển dataset hiện có.

Các lệnh ghi BM25/Qdrant phải có corpus version bất biến và physical staging collection; không ghi serving alias. Kiểm lock, job, alias/count, manifest và cấu hình embedding trước khi thực hiện. `--help` không import dữ liệu hoặc ghi corpus. Xem [SETUP](../SETUP.md), [kế hoạch cải tạo](../docs/implementation-roadmap/13-project-rehabilitation-plan-2026-11-25.md) và [RAG evidence lịch sử](../docs/reports/RAG_EVIDENCE_CHECK_2026-11-25.md).
