# Kế hoạch cải tạo cấu trúc và khả năng đọc dự án

Ngày lập: **25/11/2026**. Workspace: `C:\Users\Admin\Desktop\KLTN\LLL RAG`.

**Trạng thái: đang triển khai từng phần.** Các kết quả test/runtime trong báo cáo trước là lịch sử; tiến độ thực hiện mới được ghi ngay bên dưới.

**Tiến độ 26/11/2026 — đợt 1 một phần:** đã xác nhận agent đổi tên trước đó dừng. Đã sửa Dockerfile/Compose Core, mount Agent sang `api-core`, bảo vệ artifact theo đường dẫn mới trong `.gitignore`, cập nhật một phần hướng dẫn và test boundary. Trước sửa, hai suite cấu hình/ownership có 5 lỗi, 9 lỗi setup, 2 đạt; sau sửa đạt 16/16. Suite Core–Agent boundary đạt 11/11; Compose Core và Agent `config --quiet` đạt, dump được ignore, `git diff --check` đạt. Chưa build image, restart hay thử HTTP; chưa hoàn tất rà soát mọi đường dẫn, baseline toàn suite, namespace, shared hoặc memory. Trạng thái **source thay đổi một phần, chưa deploy**.

**Tiến độ tiếp theo 26/11/2026:** sửa Dockerfile-specific ignore để build context chứa Core; sửa đường dẫn dataset mặc định của Agent importer và output mặc định của pipeline sang thư mục mới, chưa chạy import hay ghi corpus. Pipeline có namespace `data_pipeline` trỏ đến source hiện tại để tránh xung đột package `src` khi chạy chung; đây là bước tương thích cần thay bằng packaging chính thức ở đợt 2, không coi là cấu trúc đích. Cập nhật caller/test và một số README. Bộ Core + Agent health + pipeline thu thập 636 test, chạy đạt trong process (Qdrant local có một warning); sau chỉnh import test, 18 test pipeline/import chạy lại đạt. CLI pipeline `--help`, Compose Core/Agent quiet, `git diff --check` đạt. Không có container nào hiện lên trong `docker ps`; chưa build, deploy, thử HTTP hoặc nghiệm thu Python 3.10/3.11 image. Còn các hướng dẫn và test dùng đường dẫn cũ, packaging/namespace, phân chia memory và các đợt sau.

**Đợt 2, 26/11/2026:** source Core/Agent đã chuyển vào `bodywise_core`/`bodywise_agent`, cập nhật package discovery, import, CLI, Docker/Compose và tên task Celery cố định; pipeline bridge import package Agent. Bộ hồi quy Core + Agent + pipeline chạy đạt trước bước đổi tên Docker/requirements; 38 test boundary/import và 23 test deployment/ownership/task đạt ở các lượt tiếp theo. Wheel hai dịch vụ build và import trong hai venv Python 3.13 có `--system-site-packages`; test chặn import chéo đạt, Core urgent đạt. Đây chưa phải môi trường dependency sạch. Docker image Core Python 3.10 và Agent Python 3.11 build và import trong container cô lập; image Core `sha256:74daf3b11f80f5b20267a2e94d258811efd687f9ae6e08c821bbc6292aced374`, Agent `sha256:0404b4b641f2ea0ded329accb2701ca0c237cd254e651a8aabec2da466a1e201`. Chưa deploy hoặc thử HTTP thực. Còn cần hoàn tất cấu trúc con `core`/`agent_core`, loại alias cũ có consumer, test cài đặt trong môi trường không kế thừa site-packages, đường dẫn mặc định dataset khi cài wheel, và rà tài liệu/caller lịch sử. Auto-review chặn lệnh xóa ba thư mục kiểm thử `.tmp-core-check`, `.tmp-agent-check`, `.tmp-core-wheel` theo policy; giữ nguyên, không lách.

**Tiến độ 02/12/2026:** khép namespace con, bỏ shim/alias đã hết caller, chia shared thành contracts/safety/runtime; tách test theo owner và contract, giữ đủ 637 ca baseline, hiện 656 ca đạt. Pipeline có package thật, wheel build sạch có đối chiếu inventory. Memory reasoning/proposal về Agent, Core giữ owner/consent/source và lưu pending atomic. Frontend API đã chia 11 module; 16 regression đạt. Đã deploy Core/Agent/worker/scheduler/frontend, HTTP và browser thật; sửa migration task còn thiếu, Celery result app binding và hai lỗi UI tìm được khi nghiệm thu. Corpus/alias/hash giữ nguyên. [Báo cáo và giới hạn](../reports/PROJECT_REHABILITATION_2026-12-02.md) là bằng chứng mới; các mục hiện trạng 25/11 phía dưới là snapshot lúc lập kế hoạch, không phải source hiện hành. Chưa tách sâu các hotspot còn lại hoặc đạt quality gate production.

## 1. Kết quả cần đạt

Người mới phải tìm được nơi xử lý chat, auth, hồ sơ, safety, retrieval, import và cấu hình khởi chạy mà không phải lần qua nhiều alias hoặc đoán thư mục nào là bản đang dùng. Core và Agent phải build, cài đặt và kiểm thử đúng ranh giới đã chọn.

Cải tạo lần này giữ chức năng đang có, tập trung vào quyền sở hữu code, namespace, entrypoint, test, cấu hình và tài liệu. Không viết lại sản phẩm, đổi framework, đổi database hay thêm agent để làm đẹp sơ đồ.

Không dùng số file bị xóa, số thư mục hoặc độ dài file làm thước đo thành công. Một file dài có trách nhiệm thống nhất có thể hợp lý hơn nhiều file ngắn phải import vòng qua nhau.

## 2. Hiện trạng đã đối chiếu source

| Vấn đề | Bằng chứng hiện tại | Hậu quả |
|---|---|---|
| Đổi tên backend chưa khép kín | Có `api-core/`, nhưng `api-core/Dockerfile` vẫn `COPY backend/...`; ba service Core trong Compose vẫn dùng `backend/Dockerfile` | Build mới không khớp cây thư mục hiện tại |
| Mount còn dùng đường dẫn cũ | `agent-system/compose.health.yml` còn mount snapshot, registry và corpus lock từ `../backend/...` | Có thể trỏ nhầm hoặc tạo host directory rỗng; đặc biệt nguy hiểm với registry file và lock |
| Namespace Agent phân tán | `bodywise_agent`, `agents`, `agent_core`, `harness`, `health`, `llm`, `rag`, `pipelines`, `integrations` đều là package cấp cao nhất | Khó xác định ownership, dễ đụng tên package và khó cài độc lập |
| Core dùng namespace chung chung | `api`, `auth`, `core`, `jobs`, `memory`, `persistence`, `services`; chưa có `pyproject.toml` riêng | Chạy phụ thuộc `PYTHONPATH`; tên import không thể hiện component |
| Test đặt sai owner | Nhiều test graph, LLM, RAG, import vẫn ở `api-core/tests`; `conftest.py` thêm cả source Agent | Suite Core có thể che việc import nhầm sang Agent |
| Kiểm tra boundary còn đường dẫn cũ | `test_runtime_ownership.py`, `test_core_agent_boundary.py`, `test_deployment_config.py` còn `backend/src` hoặc template ở `backend` | Có kiểm tra có thể lỗi, hoặc kiểm tra một đường dẫn không còn tồn tại và pass thiếu ý nghĩa |
| Shared trộn nhiều loại trách nhiệm | Wire schema, urgent, trust/history, deadline, thread pool, HTTP session, Redis cache cùng một cấp; chưa có README | Người đọc khó phân biệt quy tắc chung với resource riêng của từng process |
| Contract lẫn nội bộ Agent | `shared/.../agent_contract.py` chứa ID/metadata cùng cấu hình composer, embedding, retrieval và retry | Core biết chi tiết triển khai Agent nhiều hơn cần thiết |
| Import tương thích che implementation | Core có `sys.modules` alias; Agent có wildcard re-export; dependency lookup còn chuỗi `agents.graph` | Đổi tên file chưa đủ; monkeypatch và dynamic lookup có thể tiếp tục trỏ tên cũ |
| Pipeline phụ thuộc layout repo | `lifecycle_bridge.py`, `provenance_bridge.py` chèn `agent-system/src` vào `sys.path` | Chạy trong checkout có thể được nhưng cài package/chạy từ cwd khác dễ hỏng |
| Tài liệu hiện hành lệch source | `AGENTS.md`, `SETUP.md`, README component còn `backend`; Agent README còn link `domains/health_inbody/README.md` không còn trong cây hiện tại | Người dùng không có một hướng dẫn chạy đáng tin duy nhất |
| Ignore chưa theo rename | `.gitignore` còn `backend/artifacts/`, `backend/data/generated/` và ngoại lệ eval ở `backend` | Dữ liệu sinh ra, backup và fixture có thể bị phân loại sai khi chuẩn bị commit |
| Pipeline tiếp tục được đổi tên trong lúc rà soát | Đầu lượt có `data_pipeline/`; lúc kiểm liên kết đã thành `data-pipeline/`, trong khi README/ignore còn tên cũ | Workspace đang có người sửa đồng thời; phải phối hợp trước triển khai và kiểm lại baseline |
| Một số module chứa nhiều mảng cần đọc kỹ | `rag/corpus_lifecycle.py`, `pipelines/import_data.py`, `rag/search.py`, `harness/guards.py`, `persistence/personalization_service.py`, `frontend/src/lib/api.ts` | Cần tách theo trách nhiệm thực tế sau khi ổn định đường chạy; không cắt theo số dòng |

Đây là rà soát cấu trúc và một số caller/entrypoint trọng yếu, không phải tuyên bố đã đọc kỹ mọi dòng hoặc audit toàn bộ chất lượng nghiệp vụ. Không có `.codegraph/` ở root tại thời điểm rà soát; đã dùng `rg`, không tạo index.

Hai tài liệu `docs/P0_TRUST_RAG_SAFETY_REPORT_2026-08-14.md` và `docs/P1_PERSONALIZATION_REPORT.md` được AGENTS yêu cầu đọc nhưng không tồn tại tại đường dẫn đó khi kiểm lại. Không coi chúng là đã đọc; dùng các kế hoạch P0/P1 còn hiện hữu ở cuối tài liệu để lấy bối cảnh và xác minh từng invariant qua source/test. Việc sửa danh mục tài liệu bắt buộc thuộc đợt cập nhật AGENTS, không tự phục dựng báo cáo thiếu.

## 3. Kiến trúc và giới hạn phải giữ

Luồng chính: **Frontend → Core API → Agent HTTP → graph / tools / LLM / RAG**.

| Thành phần | Sở hữu | Không được kéo sang |
|---|---|---|
| `api-core` | Public API, JWT/authz, ownership, consent, PostgreSQL, hồ sơ, lưu history/facts, retention, task state, Celery, gateway Agent và OCR | Graph, chọn ký ức theo ngữ nghĩa, SDK provider, Qdrant, BM25, embedding |
| `agent-system` | Graph, specialist, harness, LLM, retrieval, health tools, web, chọn/tóm tắt/sử dụng memory, đề xuất facts, corpus admission/indexing/import | Auth người dùng và truy vấn trực tiếp DB nghiệp vụ |
| `shared` | Contract, quy tắc an toàn thuần và một số primitive có consumer thật ở cả hai bên | Logic điều phối Agent, DB nghiệp vụ, cấu hình model, resource singleton mang tên LLM/OCR |
| `frontend` | UI và client gọi Core | Gọi trực tiếp Agent, Qdrant hoặc nhận service/provider key |
| `data-pipeline` | Extract, làm sạch, chunk và điều phối xử lý offline | Tự tạo một bản corpus admission/provenance khác với Agent |
| `infra` và `ocr-paddle-services` | Hạ tầng và dịch vụ OCR độc lập | Bị viết lại chỉ để đồng nhất tên thư mục |

Các bất biến xuyên suốt:

- Urgent deterministic chạy trước DB, queue, Agent HTTP, LLM, retrieval và web. Giữ regression chứng minh không gọi các dependency đó.
- Giữ cách ly owner, consent và auth fail-closed. Không dùng identity từ client để thay auth context.
- Không bỏ injection guard, critic, citation checker, privacy, retry budget, queue bound hoặc corpus gate để test dễ pass.
- Không đổi public URL, response field, đơn vị, status code, task ID hoặc luồng đăng nhập trong đợt đổi cấu trúc.
- Không đưa Zep hoặc hệ thống memory ngoài vào lại. PostgreSQL local vẫn là nơi lưu memory nghiệp vụ.
- Provider/model lấy từ cấu hình; không gắn logic với tên model cụ thể.
- Không đổi corpus version, alias, vector dimension, tokenizer, content hash, canonical ID, manifest/checkpoint format hoặc cache key trong đợt di chuyển module.

### Quyết định memory đã thống nhất với người dùng

**Core sở hữu lưu trữ và quyền truy cập; Agent sở hữu cách sử dụng trí nhớ để suy luận.** Phân chia theo công việc cụ thể, không chuyển nguyên thư mục chỉ vì tên `memory`.

| Công việc | Owner |
|---|---|
| Đọc/ghi PostgreSQL, conversation/message/fact ID, xác nhận/xóa và retention | Core |
| Xác thực owner, consent, thời hạn hiệu lực; loại dữ liệu không được phép trước khi gửi đi | Core |
| Cung cấp snapshot dữ liệu được phép và history có giới hạn kích thước | Core |
| Chọn ký ức liên quan câu hỏi, sắp xếp context, tóm tắt khi cần và sử dụng trong graph/composer | Agent |
| Nhận diện thông tin có thể ghi nhớ từ lượt hội thoại | Agent đề xuất dữ liệu ứng viên |
| Kiểm tra proposal, gắn với user message do Core thực sự lưu, ghi pending và nhận xác nhận người dùng | Core |

Luồng đích: **Core precheck urgent → auth/owner/consent và snapshot được phép → Agent chọn context, trả lời và đề xuất facts → Core kiểm tra, lưu turn/proposal → người dùng xác nhận qua Core**. Thứ tự auth trong transport giữ contract hiện hành; urgent không chờ DB/queue/remote. Không thêm dịch vụ memory hay vector store cá nhân trong nhiệm vụ này.

Giới hạn dữ liệu có hai mục đích khác nhau: Core đặt trần payload và điều kiện được phép đọc; Agent quyết định phần nào liên quan và nên đưa vào prompt. Không để semantic selection của Agent trở thành cơ chế authorization. Tóm tắt là dữ liệu suy diễn, phải giữ nguồn và trạng thái; không tự nâng thành fact đã xác nhận hoặc bằng chứng y khoa.

Proposal của Agent là dữ liệu chưa tin cậy: Core tự gắn owner/conversation/message nguồn từ request và turn đã lưu, không lấy định danh hoặc trạng thái confirmed do Agent/client cung cấp làm thẩm quyền. Kiểm lại consent khi ghi, giữ loại fact được phép, chống trùng theo cơ chế hiện hành và không lưu proposal nếu turn nguồn chưa lưu thành công. Giai đoạn này giữ hành vi xác nhận, retention và API công khai; chưa mở rộng loại fact sức khỏe được tự động đề xuất.

## 4. Cấu trúc đích

Giữ tên component cấp root đang dùng. Không tiếp tục đổi `api-core` thành tên khác và không ép frontend thành `web-client` chỉ để giống RetailMind. Học cách phân trách nhiệm của dự án tham khảo; không sao chép nguyên kiến trúc hoặc đưa domain bán lẻ vào Health.

```text
LLL RAG/
├── api-core/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── README.md
│   ├── src/bodywise_core/
│   │   ├── api/             # HTTP routes, schemas, dependencies
│   │   ├── auth/            # identity và authorization
│   │   ├── config.py        # cấu hình Core
│   │   ├── runtime/         # wiring resource, rate limit của Core
│   │   ├── services/        # use case và gateway hiện có
│   │   ├── memory/          # persistence, owner/consent, retention; snapshot dữ liệu
│   │   ├── persistence/     # DB models/session và thao tác dữ liệu
│   │   └── jobs/            # Celery app, tasks và beat
│   └── tests/{unit,integration,contract}/
├── agent-system/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── README.md
│   ├── src/bodywise_agent/
│   │   ├── app.py           # ASGI composition root hiện có
│   │   ├── cli.py
│   │   ├── config.py        # cấu hình nội bộ Agent
│   │   ├── runtime/         # wiring/cache/session của Agent
│   │   ├── agents/          # graph, state, specialist, nodes, composer
│   │   ├── harness/         # guard, critic, citation, privacy, retry
│   │   ├── health/          # tool sức khỏe
│   │   ├── memory/          # chọn/tóm tắt context, trả lời và đề xuất fact
│   │   ├── llm/
│   │   ├── rag/
│   │   ├── integrations/
│   │   └── pipelines/      # import/indexing có kiểm soát
│   ├── tests/{unit,integration,contract}/
│   └── evals/              # dataset và runner; không coi eval là unit test
├── shared/
│   ├── pyproject.toml
│   ├── README.md
│   ├── src/bodywise_shared/
│   │   ├── contracts/      # wire schema và metadata công khai
│   │   ├── safety/         # urgent, validation và trust thuần
│   │   ├── runtime/        # primitive dùng chung có phạm vi hẹp
│   │   ├── history.py      # giới hạn history thuần
│   │   └── batch_limits.py # cùng quy tắc admission ở hai HTTP boundary
│   └── tests/unit/
├── frontend/               # giữ app/components/lib/types; chia module nóng trước
├── data-pipeline/          # tên mới quan sát được; giữ CLI offline
├── ocr-paddle-services/    # giữ package inbody_ocr và API đang dùng
├── infra/                  # database migrations, Compose, embedding, Qdrant...
├── config/                 # cấu hình local đã ignore; không gom secret vào source
├── scripts/                # chỉ orchestration/verification, không đặt business logic
├── docs/
│   ├── architecture.md     # kiến trúc hiện hành, thay vai trò tài liệu ARCH.MD
│   ├── implementation-roadmap/
│   └── reports/            # bằng chứng theo thời điểm, giữ lịch sử
├── README.md               # bản đồ dự án và đường vào tài liệu
├── SETUP.md                # hướng dẫn chạy chuẩn duy nhất
└── AGENTS.md               # chỉ dẫn agent khớp source hiện hành
```

Các đường dẫn đích trong cây trên là **đề xuất cần tạo khi đến đợt tương ứng**, không phải file đã tồn tại. Không tạo thư mục rỗng hoặc class/interface không có use case chỉ để lấp đầy cây.

Mỗi component Python có một namespace công khai. Trong mỗi component, giữ cấu trúc quen thuộc hiện có trước; không đồng thời đổi sang DDD, CQRS hay thêm repository/UoW tổng quát.

## 5. Làm rõ và thu hẹp shared

Không xóa `shared` để nhân bản safety, cũng không biến nó thành framework nội bộ. Bước đầu tổ chức theo ba nhóm dễ giải thích; phần thu hẹp thực chất là đưa **cấu hình, chính sách và resource riêng** về đúng dịch vụ. Không hứa ít file hơn nếu điều đó làm module lớn và khó đọc hơn.

| Source hiện tại trong `shared/src/bodywise_shared` | Đích và xử lý |
|---|---|
| `schemas.py` | `contracts/requests.py`: giữ wire DTO dùng ở cả Core và Agent. Schema chỉ dành cho API công khai ở lại Core |
| `agent_contract.py` | `contracts/agent.py`: giữ metadata thực sự được trả qua boundary. Đưa các setting composer/retrieval/embedding/retry và ID chỉ dùng nội bộ về Agent; timeout phía gateway thuộc Core config |
| `safety.py`, `urgent.py`, `validation.py`, `trust.py` | `safety/` với tên module tương ứng; giữ thuật toán và thứ tự precheck. Không gộp tất cả thành một file lớn |
| `history.py`, `batch_limits.py` | Giữ là hàm thuần dùng chung; test chuyển về shared |
| `budget.py` | `runtime/budget.py`: giữ deadline arithmetic và primitive chung; tách phân loại lỗi/retry dành riêng provider sang Agent nếu caller đã xác nhận |
| `execution.py` | `runtime/execution.py`: giữ bounded lane và exception chung. Tên lane, env policy, vòng đời tạo/đóng lane do từng dịch vụ sở hữu; không nhân bản cơ chế giới hạn tải |
| `http_client.py` | `runtime/http.py`: chỉ còn factory pooled HTTP tổng quát nếu cả hai còn dùng. Session LLM thuộc Agent; session OCR thuộc Core; từng app đóng resource do mình tạo |
| `cache.py` | `runtime/cache.py`: chỉ giữ kết nối/cache primitive thực sự dùng chung; TTL/key/policy LLM thuộc Agent, auth/rate-limit policy thuộc Core. Không tự đổi namespace/key/serializer khi tách |
| `logging.py` | Giữ helper chung khi còn hai consumer; cấu hình logger/handler ở startup mỗi app. Nếu chỉ còn một owner thì chuyển về owner, không ép chia sẻ |

Yêu cầu riêng:

1. `shared` không import Core/Agent/FastAPI graph/provider/Qdrant/SQLAlchemy; nhóm contract/safety không khởi tạo network, thread pool hoặc client khi import.
2. Request/response giữa hai process chỉ truyền dữ liệu JSON và deadline/budget phù hợp contract; không truyền monotonic timestamp để hai process coi là cùng clock, không serialize `RequestBudget` như resource dùng chung.
3. Core không tự mô tả cấu hình nội bộ Agent từ bản env riêng rồi gọi đó là trạng thái runtime Agent. Metadata hiện hành lấy qua boundary có sẵn nếu phù hợp; thay đổi nguồn metadata cần contract test riêng.
4. Kiểm tra consumer trước khi tách dependency Pydantic/requests/redis. Chỉ đưa requests/redis thành extras khi clean-install test chứng minh đúng; không thêm package phát hành mới cho từng primitive.
5. Shared README phải nói ai được import phần nào, điều gì bị cấm, và chỉ rõ đây là thư viện cài trong từng process, không phải một dịch vụ chia sẻ state.

## 6. Quy trình thực hiện theo đợt

### Đợt 0 — Chốt baseline và người đang sửa

- Xác nhận agent khác đã dừng hoặc phân vùng file trước mọi sửa source. Lần trao đổi trước người dùng xác nhận có agent khác đổi `backend` → `api-core`; chưa được suy đoán công việc đó đã kết thúc.
- Đọc `git status --short`, diff và file đích trước khi sửa. Ghi rõ file mới chưa track; số dòng Git báo deleted không đồng nghĩa code đã mất nếu đang chuyển sang thư mục untracked.
- Lập inventory source/test/entrypoint/CLI/Compose/Docker COPY/dynamic import, kèm bảng `source → destination → caller → test → trạng thái`. Không liệt kê secret hoặc nội dung dữ liệu người dùng.
- Chạy baseline hiện tại và ghi lỗi thực, kể cả lỗi do rename; không dùng lại con số 634 test của đợt trước làm baseline mới. Lưu danh sách pytest node ID để phát hiện test biến mất do di chuyển.
- Ghi hash file sắp chuyển để đối chiếu; nếu cần bản sao phục hồi source, chỉ sao chép file đã chọn vào vùng local được ignore. Không dùng Git HEAD làm bản rollback cho source mới chưa commit và không gom `.env`/dump vào archive source.

**Điều kiện qua đợt:** có danh sách owner, baseline và bản đồ di chuyển; không còn hai agent cùng sửa một file. Phần chưa rõ được giữ lại, không ngăn làm phần độc lập đã rõ.

### Đợt 1 — Khép kín rename backend → api-core

Phải làm trước namespace để tách lỗi đường dẫn khỏi lỗi import.

- Sửa `api-core/Dockerfile`, `api-core/docker-compose.yml`, message/template paths, Docker ignore và các host mount Agent đã nêu ở mục 2.
- Khép kín rename `data_pipeline` → `data-pipeline` đang diễn ra: kiểm CLI/config/default dataset paths, README, scripts và ignore. Không đổi ngược tên hoặc di chuyển dữ liệu lần nữa để khớp snapshot đầu lượt.
- Cập nhật `.gitignore`: bảo vệ `api-core/artifacts/`, dữ liệu generated, dump/backup đang có và các artifact thực tế; cập nhật ngoại lệ fixture/eval nhỏ có chủ đích. Dùng `git check-ignore` với đường dẫn cụ thể, không in nội dung.
- Giữ nguyên credential và file env đã có. Chỉ đổi hướng dẫn/đường dẫn sử dụng; không tạo secret mới đè secret cũ.
- Sửa `scripts/verify_core_agent_images.py` nếu có path cũ; kiểm `scripts/prepare_health_agent.py`, Docker COPY, CLI, data pipeline và subprocess tests.
- Sửa `api-core/tests/unit/test_deployment_config.py`, `test_runtime_ownership.py`, `test_core_agent_boundary.py`; thêm assertion source root phải tồn tại và có module mong đợi trước assertion “không có AI”.
- Sửa tài liệu đang hướng dẫn chạy: root README/SETUP, component README, AGENTS. Báo cáo lịch sử được giữ nguyên và gắn nhãn lịch sử ở đầu mối tài liệu khi cần.
- Trước khi dùng Compose theo cwd mới, lấy project name, service labels, network và volume names từ deployment hiện hữu. Chỉ định project name hiện hữu khi build/recreate; không để rename tạo stack/volume mới hoặc scheduler thứ hai.

**Điều kiện qua đợt:** Compose config hợp lệ, mọi COPY/bind source tồn tại đúng loại file/thư mục, test đường dẫn/boundary không kiểm một cây rỗng. Build image chỉ thực hiện khi đã đến phần kiểm chứng tương ứng; config pass chưa chứng minh runtime.

### Đợt 2 — Namespace và packaging Core/Agent

Thực hiện Core trước, Agent sau; sau mỗi phần phải có import/package test đạt rồi mới tiếp tục. Chưa trộn đợt này với tách hàm nghiệp vụ lớn.

| Hiện tại | Đích |
|---|---|
| `api-core/src/api`, `auth`, `jobs`, `memory`, `persistence`, `services` | Các thư mục cùng tên dưới `api-core/src/bodywise_core/` |
| `api-core/src/core/config.py` | `bodywise_core/config.py` |
| `api-core/src/core/rate_limit.py`, `response_cache.py` | Dưới `bodywise_core/runtime/`, sau khi kiểm consumer |
| `api-core/src/core/{cache,execution,http_client,utils}.py` | Chuyển caller sang owner/shared thật; bỏ shim khi hết caller |
| `agent-system/src/{agents,harness,health,llm,rag,integrations,pipelines}` | Các thư mục cùng tên dưới `agent-system/src/bodywise_agent/` |
| `agent-system/src/agent_core/config.py`, `response_cache.py` | `bodywise_agent/config.py`, `bodywise_agent/runtime/response_cache.py` |
| `agent-system/src/bodywise_agent/{app,bootstrap,cli,corpus,http_support,indexing,operations}.py` | Giữ trước; đọc caller rồi mới quyết định chia HTTP adapter ở đợt sau |
| `agent-system/src/bodywise_agent/memory_context.py` | Chuyển vào `bodywise_agent/memory/` khi triển khai ranh giới memory ở đợt 4; cập nhật mọi caller |

Việc đi cùng mỗi lần chuyển:

- Thêm Core `pyproject.toml`, giới hạn discovery `bodywise_core*`; Agent chỉ discovery `bodywise_agent*`. Giữ Python Core 3.10 và Agent 3.11 như image hiện tại, chưa nâng version trong đợt này.
- Giữ một nguồn dependency cho mỗi component. Chuẩn hóa Agent sang `requirements.txt`, cập nhật dynamic metadata và Docker cùng lượt; chỉ bỏ `requirements-health.txt` sau khi không còn consumer.
- Dùng ASGI canonical `bodywise_core.api.app:app` và `bodywise_agent.app:app`; giữ CLI `bodywise-agent`. Core worker/beat dùng `bodywise_core.jobs.tasks.celery_app`.
- **Celery:** giữ tên task đã serialize như `jobs.tasks.llm_handle_message` và `jobs.tasks.purge_memory` bằng tên đăng ký tường minh khi đúng với inventory runtime. Cập nhật beat/import route; không đổi tên message cùng lúc, không purge queue. Task cũ không có handler cần drain/xử lý có ghi nhận, không replay write mù.
- Sửa absolute/relative import, chuỗi monkeypatch/importlib/sys.modules, `agents.graph`, eval runner, subprocess, test fixture, package entrypoint và Docker commands. Không replace chuỗi toàn repo rồi xem như xong.
- Kiểm `Path(__file__).parents[...]` trong bootstrap, provenance, corpus lifecycle và importer: nesting thay đổi có thể làm registry, corpus, locks hoặc dataset trỏ sai. Ưu tiên path env tường minh; default local xác định một lần ở đúng owner.
- Pipeline bridge dùng import từ package Agent đã cài; bỏ chèn source vào `sys.path`. Giữ dependency offline Pipeline → Agent được ghi rõ, không kéo pipeline vào Core và không tạo bản admission thứ hai.
- Build wheel và thử cài vào môi trường sạch ngoài package source nhưng vẫn trong workspace; chạy từ cwd trung lập. Core chỉ cài Core + shared; Agent chỉ Agent + shared. Không dùng `PYTHONPATH` chéo để chứng minh độc lập.
- Gom `Dockerfile.health` → `Dockerfile`, `compose.health.yml` → `docker-compose.yml` sau khi package chạy ổn; cập nhật tất cả caller, ignore filename và docs. Giữ service name/network/project/volume đang dùng. `main.py`/`health_app.py` chỉ giữ nếu có caller đã xác nhận; ghi thời hạn chuyển caller trong cùng kế hoạch, không giữ alias vô hạn.

**Điều kiện qua đợt:** cài/import độc lập đạt; Core không cần source Agent; Agent không cần source Core; CLI/eval/import `--help` chạy mà không ghi corpus; Celery producer/consumer/beat thống nhất tên task; không còn namespace chung chung được publish từ wheel.

### Đợt 3 — Test đúng owner và shared đúng phạm vi

Chuyển test theo thứ chúng kiểm tra, không theo tiền tố tên file một cách máy móc.

| Nhóm hiện nằm ở Core | Owner đích |
|---|---|
| `test_agent_*`, `test_three_specialist_agents.py` | Agent: routing, graph, dependency, fast-path, harness |
| `test_llm_*`, `test_brain_ollama.py`, `test_embedding_input_roles.py` | Agent: provider/embedding; xác minh tên test có đúng thứ đang kiểm trước khi đổi |
| `test_rag_*`, `test_parent_retrieval.py`, `test_qdrant_collection_admin.py`, `test_vector_metadata.py`, `test_import_data.py` | Agent: retrieval, corpus và import |
| `test_shared_batch_limits.py`, deadline/validation/history/trust thuần | Shared; nếu file trộn API/graph thì tách case, giữ nguyên assertions |
| `test_first_party_auth.py`, `test_personalization_*`, `test_inbody_ocr_gateway.py`, `test_task_dispatch_idempotency.py`, `test_runtime_gateway.py` | Core |
| `test_core_agent_boundary.py`, API fast-path và ownership | Core contract/integration; fixture Agent được chỉ định rõ, không thêm Agent vào mọi test Core |
| Memory tests đang trộn lưu trữ, nhận diện fact và dựng context | Core giữ DB/consent/owner/retention; Agent giữ selection/summary/proposal; contract test kiểm snapshot và proposal qua boundary |
| `test_phase02_*`, `test_phase03_*`, `test_phase04_*`, `test_safety_and_evidence.py`, `test_prompt_injection_and_privacy.py` | Đọc từng nhóm case và phân loại; không chuyển nguyên file nếu trộn nhiều owner |

- Làm shared theo mục 5, từng nhóm một; sau mỗi bước chạy test hai consumer tương ứng.
- `api-core/tests/conftest.py` không tự thêm `agent-system/src`. Contract suite có fixture/env riêng để không làm mất ý nghĩa isolation test.
- Chuyển bốn test ở `agent-system/tests/health/` sang unit/contract theo hành vi; đổi `testpaths` đồng thời. Không để test bị bỏ khỏi discovery.
- Đối chiếu node ID trước/sau qua bảng mapping, kể cả parametrized cases; số test bằng nhau chưa đủ nếu assertion đã bị giảm.
- Không giữ test yêu cầu đường dẫn cũ sau khi caller đã đổi; giữ test bảo vệ hành vi và boundary.

**Điều kiện qua đợt:** suite Core/shared chạy không cần package Agent; suite Agent không cần Core; contract suite riêng vẫn chứng minh hai đầu tương thích. Không xóa guard/test để đạt gate và không dùng combined test path để che lỗi packaging.

### Đợt 4 — Giảm điểm khó đọc trong implementation

Chỉ bắt đầu khi namespace/test đã ổn. Chọn một module và hoàn tất test của nó trước khi sang module khác. Các tên nhỏ bên dưới là hướng phân trách nhiệm, không bắt buộc tạo đủ file nếu đọc source cho thấy không cần.

| Module sau khi đổi namespace | Hướng cải tạo có giới hạn | Invariant phải giữ |
|---|---|---|
| `bodywise_agent/rag/corpus_lifecycle.py` | Phân vùng admission/lease, manifest/release và write receipt theo caller; tách module khi giảm phụ thuộc thật | Cùng lock path cho mọi writer, fail-closed staging/alias, receipt đúng partial/unknown |
| `bodywise_agent/pipelines/import_data.py` | CLI parse riêng với vòng import/resume và encode/upsert | Stable ID/hash, checkpoint atomic, không import khi chạy `--help` |
| `bodywise_agent/rag/search.py` | Làm rõ query → snapshot pin → dense/BM25 → fusion/parent → context | Original query first, safety filter, pin cùng release, không thêm LLM call |
| `bodywise_agent/harness/guards.py` | Phân biệt input/context admission với output claim/evidence checks | Giữ toàn bộ safety/citation/critic, không giảm điều kiện vì corpus chưa đạt |
| `bodywise_agent/llm/client.py` | Tách phần payload/parse provider khi có boundary rõ; giữ adapter chung nhỏ | Model-agnostic, deadline, không retry chồng lớp, `auto` không gửi field đoán |
| `bodywise_core/persistence/personalization_service.py` | Làm rõ profile, measurements, goals, plans, progress; tách từng nhóm có caller riêng | Transaction owner, auth owner, consent, response và đơn vị giữ nguyên |
| `bodywise_core/services/chat_service.py`, `memory/chat.py` | Core tạo snapshot hợp lệ, dispatch, lưu turn và nhận proposal; Agent chọn/dựng context để suy luận | Urgent trước DB/queue; task/history/owner không lệch |
| `bodywise_agent/memory/` và `bodywise_core/memory/` | Thực hiện ranh giới memory đã chốt ở mục 3; tách logic thuần khỏi persistence | Không đọc DB từ Agent, không tự xác nhận fact hoặc tăng phạm vi dữ liệu được phép |

Không thêm `BaseService`, `GenericRepository`, event bus, plugin registry hay abstraction nhiều tầng nếu không có vấn đề cụ thể mà cấu trúc hiện tại không giải quyết được. Không vừa chuyển file vừa sửa thuật toán retrieval hoặc threshold y khoa.

`personalization.py` và `personalization_service.py` phải đọc toàn bộ consumer trước khi hợp nhất; tên giống nhau không chứng minh chức năng trùng. File `common.py` chỉ tách khi đã xác định nhóm trách nhiệm; không đổi thành `utils.py` rồi giữ nguyên hỗn hợp bên trong.

Các bước cụ thể cho memory, sau khi namespace và test đã ổn:

1. Lần caller của `api-core/src/memory/{chat,context,store}.py`, `persistence/personalization_service.py`, `services/agent_gateway.py`, `agent-system/src/bodywise_agent/memory_context.py` và `agent-system/src/agents/context.py`. Các đường dẫn này là điểm bắt đầu quan sát được lúc lập kế hoạch; xác minh lại sau đợt namespace.
2. `store.py` hiện có cả `propose_from_turn`; tách phần nhận diện ứng viên thuần sang Agent, giữ validation/ghi pending/confirm/delete trong Core. Không chuyển SQLAlchemy model/session hoặc hàm ghi DB sang Agent.
3. Core vẫn truy vấn và lọc dữ liệu theo owner/consent/retention, giữ hard limit và metadata nguồn. Tách việc chọn theo câu hỏi, render prompt và trả lời từ snapshot về `bodywise_agent/memory/`; tận dụng module hiện có, không dựng một framework memory mới.
4. Định nghĩa snapshot/proposal bằng DTO tối thiểu ở shared contract. Nếu cần bổ sung field nội bộ, triển khai theo thứ tự bên nhận hỗ trợ trước, bên gửi dùng sau; default tương thích, không đổi response công khai. Không dùng cùng tên `memory_proposals` cho cả ứng viên chưa lưu và fact pending đã được Core lưu mà không phân biệt ở internal DTO.
5. Core hiện đặt `memory_proposals=[]` rồi gọi `store.propose_from_turn` sau khi lưu turn. Khi chuyển phải cập nhật cả producer/consumer; không để bước này ghi đè hoặc bỏ mất đề xuất Agent. Public response chỉ trả kết quả đã được Core kiểm và lưu theo contract hiện có.
6. Viết regression cho snapshot không có consent, ký ức hết hạn, proposal sai loại/giả owner hoặc message nguồn, duplicate, consent bị rút trước ghi, lưu turn thất bại và timeout. Selection/tóm tắt không được tự thêm thông tin; nếu không đủ budget thì xử lý có giới hạn hoặc bỏ qua và ghi trạng thái phù hợp. Không thêm LLM call bắt buộc cho greeting/BMI/urgent.

**Điều kiện qua đợt:** mỗi lần tách có mapping symbol/caller, test không suy yếu và không đổi hành vi quan sát được ngoài lỗi đã được tái hiện, sửa và ghi riêng.

### Đợt 5 — Frontend, pipeline, tài liệu và artifact

- Frontend hiện đã có component theo chat/inbody/profile/search; giữ cách tổ chức đó. Chia `frontend/src/lib/api.ts` thành `lib/api/{client,auth,chat,profile,measurements,memory,search,tools}.ts` theo consumer thật, không tạo file rỗng. Giữ một nơi xử lý token/refresh/error/timeout.
- Chuyển caller sang import trực tiếp; tránh barrel `index.ts` import vòng giữa auth và client. Không đổi API URL hoặc hành vi refresh/logout trong đợt tách.
- Chia `ProfileAndGoals.tsx` theo các form thực sự độc lập nếu cần; giữ validation và consent UI. Không thiết kế lại giao diện cùng lúc.
- `mockData.ts`: xác định consumer demo/fallback, ghi rõ trong UI nếu đang hiển thị dữ liệu mẫu; không xóa dữ liệu mẫu còn dùng hoặc biến nó thành dữ liệu server giả.
- Giữ CLI `data-pipeline/run_pipeline.py`, kiểm toàn bộ import, configs và path khi chạy từ hướng dẫn chuẩn. Chưa đổi tên component thêm lần nữa, chưa tạo package chung mới chỉ vì hai file bridge.
- OCR đã có namespace `inbody_ocr`; giữ API/feature flag. Chỉ sửa tài liệu/path bị ảnh hưởng, không đưa OCR vào Agent để cây trông đều.
- Root README là bản đồ ngắn; SETUP là nơi hướng dẫn chạy. Component README chỉ mô tả ownership, entrypoint, config và test riêng; dẫn link SETUP thay vì chép nhiều runbook lệch nhau.
- Hợp nhất nội dung kiến trúc còn đúng từ `ARCH.MD` vào `docs/architecture.md`, sửa link và chỉ bỏ file cũ khi không còn consumer. Cập nhật `docs/README.md`, roadmap index và `AGENTS.md` theo namespace/lệnh mới.
- Giữ reports có ngày làm lịch sử; không rewrite kết quả cũ thành kết quả mới. Không xóa report chỉ vì nó nói về đường dẫn cũ.
- Lập bảng artifact có path tuyệt đối, vai trò, writer/reader, hành động và rủi ro. Chỉ dọn cache/test artifact đã xác minh. Không xóa hoặc di chuyển corpus, BM25 snapshot, registry review, manifest, checkpoint, migration, model, `.env`, dump, volume hoặc dữ liệu người dùng.
- Các thư mục `.tmp-*`/`.audit-e5-cache` không tự động là rác. Phải đọc vai trò và tiến trình liên quan; nếu cơ chế automatic approval review từ chối một hành động dọn, ghi nguyên nhân và không tìm cách lách.

**Điều kiện qua đợt:** người đọc có một bản đồ và một runbook nhất quán; frontend build/test đạt; pipeline import/CLI không phụ thuộc cwd ngầm; mỗi artifact bị xóa có bằng chứng, dữ liệu bền vững được giữ.

### Đợt 6 — Build, triển khai và nghiệm thu thật

Phần này là một bước triển khai riêng sau source/test, không tự chạy trong lúc lập kế hoạch.

1. Kiểm Docker context/project, container labels, image ID, network, volume, worker/beat đang chạy. Không dùng `down -v`, prune, reset DB, xóa queue hoặc đổi project name để “làm sạch”.
2. Trước recreate/restart, ghi import process/job, Celery active/reserved/scheduled, lock holder, point count, collection status, aliases và manifest/release cuối. Có import/write đang chạy thì giữ nguyên dịch vụ liên quan và xử lý lịch cutover; không restart giữa chừng.
3. Validate Compose với `config --quiet`, kiểm host bind đúng path/type. Không in `.env` hoặc resolved config chứa secret.
4. Build Core và Agent mới; ghi image ID và source hash phù hợp, kiểm nội dung wheel/image. Core không copy/install Agent; Agent không copy/install Core; dependency được xét cả transitive trước khi kết luận.
5. Cutover Agent trước rồi Core/API/worker/scheduler; giữ một scheduler, service DNS, DB và volume hiện hữu. Thử health/readiness sau mỗi bước. Nếu có thay đổi frontend thì build/recreate frontend tương ứng.
6. Thực hiện ma trận ở mục 7 qua HTTP thật và browser với identity tổng hợp đúng luồng auth. Không ghi token, PII hoặc secret vào evidence.
7. Đối chiếu count/alias/manifest sau triển khai; các smoke không được ghi collection đang phục vụ. Nếu cần thử write, dùng staging được cho phép riêng và ghi receipt.
8. Nếu lỗi, quay lại image đã ghi nhận bằng cấu hình tương ứng và giữ dữ liệu. Không rollback bằng reset workspace, không phục hồi DB/corpus chỉ để khớp source cũ. Ghi phạm vi nào đã nhận code mới.

**Điều kiện qua đợt:** có bằng chứng package → image → process → HTTP/browser; biết chính xác phần đã deploy, phần chưa kiểm và lỗi còn lại. Cải tạo cấu trúc không đồng nghĩa đạt RAG beta hoặc production.

## 7. Ma trận kiểm chứng bắt buộc

| Phạm vi | Kiểm chứng | Kết quả cần có |
|---|---|---|
| Packaging | Build/cài wheel sạch, cwd trung lập, không `PYTHONPATH` chéo | Không thiếu module/resource; Core và Agent độc lập |
| Import boundary | Subprocess chỉ cài owner + shared; chặn import package bên kia và AI SDK phía Core | Test thật sự chạy source root tồn tại; không pass nhờ thư mục rỗng |
| Safety | Urgent, phủ định, lời chào kèm triệu chứng; dependency DB/queue/LLM/RAG/web bị đặt hàm gây lỗi | Fast-path vẫn trả đúng, không gọi dependency bị cấm |
| Auth/owner | Hai identity; conversation/fact/profile/measurement/task ID của người khác; thiếu/sai token | Không lộ/ghi dữ liệu chéo; 401/403/404 theo contract |
| Memory Core–Agent | Snapshot đúng consent/expiry, selection/summary chỉ dùng nguồn được cấp, proposal bị giả mạo/trùng, consent đổi hoặc turn chưa lưu | Agent không đọc DB; Core từ chối ghi trái phép, giữ confirmation/retention; không mất proposal do ghi đè response |
| Agent HTTP | Service key thiếu/sai/đúng, payload sai, timeout/upstream lỗi | Giữ status/response semantics; không tự retry write |
| Celery | Tên task producer/registry/beat, owner check, deadline, duplicate dispatch | Task nhận đúng handler; một scheduler; không làm mất task cũ |
| Shared runtime | Deadline/cancellation, queue bound, permit khi thread còn chạy, đóng session và cache policy | Không tăng concurrency ngầm, không giải phóng permit sớm, không đổi key |
| Corpus | Admission/lock/alias/manifest/resume/receipt và invalid vector | Không mở đường ghi vòng gate, không đổi serving corpus |
| Compose | Infra, Core, Agent, embedding, frontend bằng config quiet | Đúng file/env/mount/project/network; không lộ secret |
| HTTP liveness/readiness | Core `/health`, `/health/ready`; Agent `/health`, `/internal/v1/ready` có service auth | Phân biệt process sống với dependency ready; không suy ra LLM đã load |
| HTTP chức năng | `/agent/answer`: greeting, BMI 72 kg/170 cm, urgent, PBF, nutrition, exercise, medical caution; `/tools/bmi` input âm | Fast-path đúng, input âm 422, không route rỗng; ghi status/latency/citation thật |
| HTTP corpus limits | Payload vượt số document và số ký tự qua hai boundary | 422 trước write; không chạm corpus đang phục vụ |
| Browser | Đăng nhập/refresh, chat, dashboard, profile, nhập measurement, xem/xóa fact; OCR nếu bật | UI gọi Core, phản ánh dữ liệu owner thật; không thay bằng HTTP `/` 200 |
| Frontend | Test có sẵn, TypeScript, production build; lint phần đổi | Không hỏng auth/client/UI do tách module |
| Repo | `git diff --check`, đối chiếu move map và test discovery, rà stale reference | Không whitespace lỗi mới, không bỏ sót caller/test, không đổi file ngoài phạm vi |

Đo P95 urgent/BMI với cỡ mẫu được ghi rõ và dưới tải phù hợp, không gọi một lượt 6 ms là P95. So với baseline cùng cấu hình model/corpus/device. Các ngưỡng mục tiêu ở roadmap vẫn áp dụng, nhưng phần đo chưa chạy phải ghi `NOT_RUN`, không thay bằng suy đoán.

Các lệnh mẫu **sau khi đã tạo cấu trúc đích**, chạy từ repo root; `python` phải là interpreter/môi trường đúng component:

```powershell
# Core environment: Core + shared, không cài Agent
python -m pip install -e ./shared -e ./api-core
python -m pytest api-core/tests/unit shared/tests/unit -q -p no:cacheprovider

# Agent environment riêng: Python 3.11, Agent + shared, không cài Core
python -m pip install -e ./shared -e './agent-system[dev]'
python -m pytest agent-system/tests -q -p no:cacheprovider

# Contract environment riêng: cài hai package để kiểm hai đầu;
# không dùng kết quả suite này làm bằng chứng Core isolation
python -m pytest api-core/tests/contract api-core/tests/integration -q -p no:cacheprovider

# Frontend
Push-Location frontend
npm test
npx tsc --noEmit
npm run build
Pop-Location

# Compose: dùng env thực đã tồn tại, không in config đã resolve
docker compose --env-file api-core/.env -f infra/docker-compose.infra.yml config --quiet
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f api-core/docker-compose.yml config --quiet
docker compose --env-file api-core/.env --env-file config/.env.health-agent -f agent-system/docker-compose.yml config --quiet
docker compose --env-file infra/embed_serving/.env.serving -f infra/embed_serving/docker-compose.serving.yml config --quiet
docker compose --env-file frontend/.env -f frontend/docker-compose.yml config --quiet

git diff --check
```

Đây không phải script tự chạy liền trong cùng venv. Người triển khai phải bổ sung test dependency còn thiếu trong nhóm dev của owner và cập nhật lệnh theo test đã phân loại. Không pip install thêm AI SDK vào Core để làm test Agent đặt sai chỗ pass.

## 8. Quy tắc đặt tên và giữ code dễ đọc

- Component folder hiện có giữ nguyên; Python package dùng `bodywise_core`, `bodywise_agent`, `bodywise_shared`; module/function dùng `snake_case`, React component dùng `PascalCase`.
- Dùng tên phản ánh hành vi; không đặt module mới thành `common2`, `utils_new`, `final`, `backup`, `legacy` nếu không có vai trò và caller được mô tả.
- Không tạo re-export `*`, alias `sys.modules` hoặc nhiều ASGI entrypoint mới để che import chưa chuyển. Alias tạm chỉ dùng cho consumer thật và có kế hoạch gỡ.
- Public boundary có type/schema rõ; route đọc được theo thứ tự auth/validation → use case/gateway → response. Không đưa framework dependency vào helper thuần.
- Resource được tạo/đóng tại composition root hoặc owner cụ thể, không kết nối network chỉ vì import DTO/safety.
- Không có chỉ tiêu bắt buộc mỗi file dưới N dòng. Chia file khi có nhóm trách nhiệm/caller độc lập, tránh một hàm nghiệp vụ phải nhảy qua nhiều lớp vô ích.

## 9. Theo dõi tiến độ và Definition of Done

| Đợt | Trạng thái ban đầu | Bằng chứng phải bổ sung |
|---|---|---|
| 0. Baseline/coordination | Đạt 02/12; agent khác đã dừng | 637 baseline; hash và mapping 322 hàm test, không thiếu baseline |
| 1. Khép rename | Đạt source và local runtime | Mount/path hiện hành; giữ project/volume; Compose quiet |
| 2. Namespace/package | Đạt 02/12 | Image Python 3.10/3.11 riêng; wheel sạch/inventory; CLI và task registry ổn định |
| 3. Test/shared | Đạt 02/12 | 656 ca; Core/Agent/shared/pipeline chạy riêng; contract 45 ca |
| 4. Implementation | Đã làm memory và hotfix runtime; không tách sâu hotspot khác | Agent proposals/context; Core atomic validation/persistence; Celery binding/schema regression |
| 5. Frontend/docs/artifact | Đạt phần source/UI; cache build cũ giữ vì policy chặn | API 11 module; 16 test; production image/browser; docs hiện hành và cleanup evidence |
| 6. Deploy/runtime | Đạt local trong ma trận đã ghi; không phải production gate | 44 lượt HTTP, browser, P95 mẫu nhỏ, corpus/hash không đổi; OCR/soak/restore chưa chạy |

Mỗi đợt cập nhật trực tiếp bảng này với ngày, file thay đổi và link bằng chứng; không tạo một báo cáo cho mỗi vài import. Khi kết thúc tạo một báo cáo tổng hợp `docs/reports/PROJECT_REHABILITATION_<ngày-thực-hiện>.md`, nêu:

- Mapping file đã chuyển/xóa và caller đã cập nhật; file giữ lại cùng lý do.
- Thay đổi dependency/config và những contract được giữ ổn định.
- Test đã chạy, command, kết quả, test bị đổi node ID; lỗi có sẵn và lỗi mới.
- Source đã sửa, image đã build, process đã recreate, runtime đã nhận code hay chưa.
- HTTP/browser/P95/corpus trước–sau, giới hạn mẫu và phần `NOT_RUN`/`BLOCKED`.
- Vấn đề nghiệp vụ/chất lượng còn lại, tách khỏi kết quả cải tạo cấu trúc.

Task chỉ hoàn tất khi cấu trúc đích đã khép kín cả import, packaging, dynamic lookup, Docker, worker, pipeline, frontend consumer và runbook; không còn shim vô chủ; test không suy yếu; rollout cần thiết có evidence thật. Nếu mới đạt source/test, ghi **source-ready, chưa deploy**.

Những việc không được suy ra là đã giải quyết: review y khoa còn thiếu, citation precision/recall chưa đánh giá độc lập, reconciliation task sau worker crash, restore backup và soak test. Chúng được xử lý bằng nhiệm vụ riêng có kiểm chứng, không đổi tên file rồi đánh dấu xong.

## 10. Chỉ dẫn giao cho agent triển khai

Thực hiện theo thứ tự **0 → 1 → 2 → 3 → 4 → 5 → 6**. Bắt đầu bằng kiểm tra current worktree và phối hợp người đang sửa; không coi cây thư mục trong tài liệu là source hiện tại. Đọc file/caller trước mỗi patch, làm từng đợt có gate, giữ mọi thay đổi chưa commit và dữ liệu bền vững. Không tự commit/stage/push. Khi gặp file chưa rõ vai trò, giữ file đó và tiếp tục phần độc lập đã có bằng chứng. Không thay nhiệm vụ cải tạo bằng đợt xóa hàng loạt hoặc viết lại kiến trúc.

Tài liệu cần đọc cùng kế hoạch:

- [AGENTS.md](../../AGENTS.md), [SETUP.md](../../SETUP.md), [roadmap](README.md).
- [Core README](../../api-core/README.md), [Agent README](../../agent-system/README.md), [Pipeline README](../../data-pipeline/README.md), [Frontend README](../../frontend/README.md).
- [Core–Agent independence](../reports/CORE_AGENT_INDEPENDENCE_2026-11-25.md), [RAG evidence](../reports/RAG_EVIDENCE_CHECK_2026-11-25.md), [shared batch validation](../reports/SHARED_BATCH_VALIDATION_2026-11-25.md).
- [Kế hoạch P0 safety hiện có](00-p0-trust-rag-safety.md), [kế hoạch P1 personalization hiện có](01-p1-progress-and-personalization.md). Đây là kế hoạch tham chiếu, không phải hai báo cáo thiếu được nhắc ở mục 2.
