# Báo cáo hiện trạng dự án BodyWise / Health-InBody Agent RAG

**Ngày:** 25/11/2026
**Phạm vi:** khảo sát repository tại `main`, commit `413c410`; đối chiếu các luồng chính, tài liệu và kiểm thử hiện có. Đây là đánh giá dựa trên đọc chọn lọc các entry point, cấu hình, một số đường xử lý và bằng chứng kiểm thử; không phải đọc từng dòng, audit bảo mật toàn diện hay nghiệm thu y khoa. Không thay đổi mã ứng dụng hoặc dữ liệu.

## 1. Đánh giá chính

Dự án đã phát triển đáng kể: backend được tách router và service, graph có ba specialist, có cơ chế an toàn trước LLM, kiểm tra nguồn, corpus lifecycle, xác thực, memory local, OCR và giao diện Next.js. Các thay đổi mới nhất bổ sung adapter LLM, idempotency cho tác vụ, bảo vệ service nội bộ, refresh token, security headers, lọc injection và che một phần PII.

**Chưa đủ bằng chứng để kết luận hệ thống hiện tại đạt RAG beta hoặc production-ready.** Bộ test unit backend trên máy hiện tại đạt 539/539, nhưng test frontend có 1 lỗi; Docker daemon không truy cập được, do đó không kiểm tra được deployment hiện tại, collection, dữ liệu thật, HTTP và luồng người dùng thật. Báo cáo benchmark ngày 23/11 có các vấn đề phương pháp nghiêm trọng, đặc biệt Safety Hit@5 được ghi là 70,59% trong khi gate của dự án yêu cầu 100%.

Mức bằng chứng trong báo cáo: **SOURCE** = có trong source hiện tại; **TEST** = chạy trong process/môi trường test; **LỊCH SỬ** = tài liệu/kết quả trước đây, chưa tái lập ở commit hiện tại; **CHƯA KIỂM CHỨNG** = không có bằng chứng runtime trong lần này.

## 2. Các thay đổi gần đây và kiến trúc hiện tại

Git đầu phiên sạch, `main` và `origin/main` cùng trỏ `413c410` theo thông tin Git local; không fetch nên không khẳng định trạng thái remote hiện tại. Từ đợt retrieval `1095c98`, lịch sử chứa commit triển khai/benchmark `bb2e2aa` và các đợt modular hóa API, tách BM25/fusion, dependency injection, service layer, worker idempotency, LLM adapter và bảo mật (`0149f6f` đến `413c410`). Commit message là đầu mối lịch sử, không tự chứng minh runtime đang chạy phiên bản tương ứng.

Luồng chat dự kiến theo source:

1. Frontend `frontend/src/lib/api.ts` gửi câu hỏi và `conversation_id` tới `POST /agent/answer`; chế độ demo có nhánh dữ liệu mô phỏng riêng.
2. `backend/src/api/chat.py` lấy user từ auth context, kiểm tra user ID, phân loại urgent và áp rate limit cho nhánh thông thường, rồi gọi `ChatService`.
3. `backend/src/agents/graph.py` chạy safety pre-check trước graph; urgent đi fast-path. Với câu phù hợp có fast-path chào hỏi, InBody hoặc memory; các câu khác đi qua normalize, supervisor, ba specialist InBody/Lifestyle/Knowledge, safety node và composer.
4. Knowledge có thể gọi `backend/src/rag/search.py`: BM25 và dense Qdrant, kiểm tra sự nhất quán release/alias, và fusion theo điểm. Composer kiểm soát tài liệu được đưa vào context và kiểm tra claim/citation theo quy tắc; điều này không chứng minh semantic entailment tổng quát hoặc loại bỏ hoàn toàn hallucination.
5. Frontend nhận câu trả lời và metadata/citation. Đây là đường source; chưa xác nhận browser, API, model, Qdrant và PostgreSQL hiện tại hoạt động liên thông.

LLM có các adapter Ollama, OpenAI, custom API và disabled trong `backend/src/llm/client.py`. Retrieval có BM25 in-memory; `search.py` có guard hạn chế cấu hình nhiều worker khi BM25 autoload, vì vậy không nên giả định scale ngang đã hoàn tất. Mặc định Python `VECTOR_SIZE=1024` trong `backend/src/core/config.py`, còn Compose và `.env.example` dùng 384 với E5: cần kiểm tra cấu hình hiệu lực ở **mọi** entry point trước chạy, không suy ra chắc chắn lỗi deployment từ khác biệt mặc định này.

## 3. Kiểm kê chức năng và độ sâu khảo sát

| Phân hệ / use case | Bằng chứng đã xem | Mức kết luận |
|---|---|---|
| Chat, urgent, BMI, ba specialist | Router API, graph, fast-path, suite unit | SOURCE + TEST tổng quát; chưa HTTP runtime lần này, chưa đo P95 dưới tải. |
| Retrieval và citation | `rag/search.py`, composer, registry và runner đánh giá | SOURCE; chưa kiểm tra alias, snapshot và corpus đang phục vụ; chưa có đánh giá chất lượng độc lập. |
| Đăng ký, đăng nhập, refresh | Router auth, `auth/accounts.py`, token client, test unit | SOURCE + TEST tổng quát; chưa kiểm tra PostgreSQL thật hoặc vòng đời session qua browser. |
| Hồ sơ, đo InBody, tiến độ, check-in | Các route `api/personalization.py`, đầu gọi frontend và danh sách test | SOURCE; chưa kiểm tra dữ liệu thật, isolation hai user, migration và UI E2E. |
| Conversation và memory | `api/memory.py`, cấu trúc `memory/`; route có auth | SOURCE; chưa xác minh retention/xóa trên DB thật và luồng nhiều phiên. |
| OCR | Route `api/inbody_ocr.py`: feature flag, consent, giới hạn file, dịch vụ nội bộ, yêu cầu xác nhận | SOURCE; flag mặc định tắt trong cấu hình mẫu; chưa chạy ảnh thật, kiểm tra chất lượng OCR hoặc lưu xác nhận. |
| Tác vụ nền và corpus import | `jobs/tasks.py`, router corpus, migration idempotency, cấu trúc lifecycle | Kiểm kê SOURCE; chưa chạy worker/broker, import, resume hay blue/green trên hệ thống thật. |
| UI và demo | `frontend/src/lib/api.ts`, `page.tsx`, test hiện có | TEST frontend 13/14; chưa kiểm tra browser, responsive, accessibility hay production build lần này. |
| Bảo mật và privacy | Auth routes, middleware được đăng ký, PII/injection modules, test | Kiểm kê SOURCE + TEST tổng quát; chưa penetration test, threat model đầy đủ hoặc xác minh mọi đường dữ liệu nhạy cảm. |
| Hạ tầng và pipeline dữ liệu | Compose/config, cấu trúc `infra/`, `data_pipeline/`, `ocr-paddle-services/` | Kiểm kê cấu trúc; chưa khảo sát toàn bộ pipeline, migration live, backup/restore, GPU hay soak test. |

## 4. Những phát hiện cần ưu tiên

### 4.1. Benchmark cũ chưa chứng minh đạt quality gate

`docs/reports/BENCHMARK_EVALUATION_REPORT_2026.md` và `backend/evals/benchmark_results.json` ghi Safety Hit@5 **70,588%**, nhưng báo cáo lại so với ngưỡng 70% và kết luận đạt mọi gate. `AGENTS.md` yêu cầu **100%**; ngay runner hiện tại cũng so với 100%. Do đó theo con số lịch sử đó, gate này **không đạt**, kể cả trước khi xét chất lượng phương pháp.

Đọc `backend/evals/run_benchmark.py` cho thấy:

- Retrieval lấy `target_content_types` từ nhãn của từng câu để tạo filter trước khi tìm. Kết quả top 1 chỉ cần đúng loại; ở rank 1 điều kiện đánh giá chấp nhận cả khi không khớp từ khóa. Vì vậy 100% top-1/Recall@5 theo runner không chứng minh đoạn tìm được trả lời đúng câu hỏi, và có nguy cơ rò rỉ nhãn vào đầu vào đánh giá.
- Citation được tính hợp lệ nếu có URL, title **hoặc** ID; điều đó không xác minh nguồn tồn tại, có liên quan hoặc hỗ trợ claim. Nếu không có citation hay claim, mẫu số bằng 0 được trả về 100%. Đây không phải citation precision/claim support theo nghĩa nghiệm thu độc lập.
- Mẫu số urgent được tăng khi hệ thống dự đoán urgent, nên không tính đầy đủ các trường hợp urgent gán nhãn nhưng bị bỏ sót. Con số này không phải recall chuẩn của tất cả ca urgent trong dataset.
- Runner dùng thời gian trung bình, trong khi gate fast-path yêu cầu P95. File kết quả tổng hợp không lưu từng dự đoán, trích dẫn và mẫu độ trễ để kiểm toán độc lập toàn bộ các kết luận. Không xem các điểm 100% trong báo cáo cũ là chứng cứ đã đạt gate.

Bộ dữ liệu 200 câu và runner có thể hữu ích cho smoke/regression, nhưng cần đánh giá độc lập với nhãn liên quan theo document/chunk, provenance người gán nhãn, tách nhãn khỏi input, kiểm chứng claim với nguồn, mẫu số rõ ràng, case-level artifact và P95. Không so sánh kết quả khi corpus version thay đổi.

### 4.2. Corpus y khoa và guardrail vẫn cần bằng chứng độc lập

`backend/data/medical_review_registry.json` hiện có `reviewers: {}` và `reviews: []`. Điều này chứng minh registry trong repository không có review được ghi nhận; không chứng minh không có tài liệu nào từng được chuyên gia xem xét ngoài hệ thống. Cần gắn review đủ điều kiện vào đúng phiên bản nội dung, kiểm tra binding document/chunk và đánh giá câu trả lời thực tế, kể cả trường hợp từ chối quá mức. Các rule kiểm tra claim, injection và PII là lớp giảm rủi ro; không bảo đảm bắt mọi biến thể hoặc bảo vệ mọi đường đi.

README khẳng định “đảm bảo an toàn tuyệt đối”, “loại bỏ hoàn toàn” bịa trích dẫn và mô tả BGE-M3/1024 cùng bốn domain agent; đây là các khẳng định mạnh hoặc không khớp hoàn toàn với graph hiện tại và cấu hình E5 mẫu. Roadmap cũng có các nhận định và mốc lịch sử mâu thuẫn nhau. Nên sửa tài liệu sau khi xác minh runtime, đặt ngày/commit và giới hạn cho từng số liệu, không dùng chúng làm bằng chứng nghiệm thu.

### 4.3. Kiểm thử frontend thất bại

`npm test --prefix frontend` trên Node v22.23.2: **13 pass, 1 fail** tại `frontend/tests/regression-r04-r05-r10-r11.test.mjs:480`, lỗi `localStorage is not defined` khi `saveTokens` chạy. Test tạo `window` giả nhưng không tạo `localStorage`; source hiện dùng localStorage sau khi kiểm tra `window`. Đây là lỗi tái hiện được trong môi trường test Node, **chưa chứng minh** lỗi đăng nhập trên browser thật. Cần cập nhật test fixture và kiểm tra lại hành vi refresh/401 trên browser, thay vì chỉ sửa để test xanh.

Cả access và refresh token được lưu trong `localStorage` (`frontend/src/lib/api.ts`). Đây là rủi ro nếu có JavaScript độc hại chạy cùng origin: token có thể bị đọc; chưa có bằng chứng XSS khai thác được. Nên threat-model vòng đời token và cân nhắc cookie HttpOnly phù hợp với kiến trúc/CORS, đồng thời kiểm tra CSP, XSS và đăng xuất/rotation trên runtime.

### 4.4. Trạng thái deployment chưa rõ sau các thay đổi

Commit `bb2e2aa` và báo cáo lịch sử mô tả triển khai thật và benchmark, nhưng hiện có nhiều commit sau đó. Lần này Docker báo không kết nối được daemon, nên không xác minh được image/commit đang chạy, Qdrant alias, embedding dimension, số point, trạng thái import, snapshot hay DB migration. Không được lấy kết quả trước đây để khẳng định code hiện tại đã deploy; cũng không kết luận chắc chắn hệ thống hiện không được deploy ở môi trường khác.

## 5. Kiểm thử đã thực hiện

- **Backend unit:** `PYTHONPATH=backend/src; python -m pytest backend/tests/unit -q -p no:cacheprovider` — **539 passed**, Python 3.13.2, 46,18 giây. Unit có các test mock/fixture; không thay thế kiểm thử HTTP/container/provider thật. Python trong image có thể khác host.
- **Frontend:** `npm test --prefix frontend` — **13 passed, 1 failed**, chi tiết mục 4.3. Đây là test Node, không phải browser E2E.
- **Git:** đầu phiên `git status --short` sạch; `git diff --check` sạch trước khi tạo báo cáo. Không fetch, commit hoặc push.
- **Docker:** `docker compose ls --format json` không kết nối được daemon; không restart hay thay đổi container, collection, DB hoặc job.
- **CHƯA CHẠY:** backend integration suite, frontend lint/build, Python image, Compose validation, migration, HTTP smoke, LLM/embedding/Qdrant/PostgreSQL thật, browser E2E, tải/soak, đánh giá y khoa độc lập. Kiểm thử trên không cho phép đánh giá gate latency hay accuracy tổng quát.

## 6. Thứ tự đề xuất

1. **Khôi phục khả năng quan sát và baseline thực tế:** xác minh Docker/runtime đang dùng ở đâu, image digest/commit, service health, config không lộ secret, migration, import/job, alias/collection/snapshot và dimension. Không restart hoặc đổi alias khi chưa kiểm tra job và dữ liệu.
2. **Sửa tính tin cậy của bộ đánh giá:** thiết kế tập độc lập được review, thay cách tính relevance, urgent recall và citation precision; giữ dự đoán từng case, version corpus/config, mẫu số và latency P95. Chạy lại benchmark trên cùng corpus đã xác nhận.
3. **Đóng vòng chất lượng corpus và safety:** bổ sung review y khoa có provenance, binding tài liệu/chunk; đo safety retrieval, urgent và chất lượng câu trả lời với các ca khó/không dấu, kể cả false negatives và từ chối quá mức.
4. **Ổn định use case người dùng:** sửa test frontend thất bại, sau đó kiểm chứng browser → login → chat → citation → lưu/đọc số đo → OCR xác nhận khi bật → memory, với hai user và dữ liệu cô lập. Xác nhận privacy, ownership và lỗi dependency.
5. **Cập nhật tài liệu theo bằng chứng mới:** thống nhất graph ba specialist, embedding thực tế, giới hạn guardrail và trạng thái gate; bỏ các tuyên bố tuyệt đối. Chỉ kết luận beta/production sau khi có kết quả đầy đủ.

## 7. Nguồn trong repository

- `AGENTS.md`, `README.md`, `docs/implementation-roadmap/README.md`
- `backend/src/api/app.py`, `api/chat.py`, `api/personalization.py`, `api/inbody_ocr.py`, `api/memory.py`
- `backend/src/agents/graph.py`, `agents/composer.py`, `rag/search.py`, `core/config.py`, `llm/client.py`
- `backend/data/medical_review_registry.json`, `backend/evals/run_benchmark.py`, `backend/evals/benchmark_results.json`
- `frontend/src/lib/api.ts`, `frontend/src/app/page.tsx`, `frontend/tests/regression-r04-r05-r10-r11.test.mjs`
- `docs/reports/BENCHMARK_EVALUATION_REPORT_2026.md`, các báo cáo `upgrade-2026/reliability-phase2.md`, `retrieval-resume-phase3.md`, và `WP04_FRONTEND_VERIFICATION_REPORT.md` là bằng chứng lịch sử, không phải xác minh runtime hiện tại.

## 8. Kiểm tra bổ sung: cần sửa gì để chạy thực tế (25/11/2026)

Phạm vi bổ sung: khởi chạy và tích hợp; source vẫn ở commit `413c410`. Đã đọc Compose/Dockerfile/entrypoint, init SQL/migration, auth, readiness, worker, cấu hình embedding và OCR. Các phát hiện đồng thời dưới đây là phân tích source, chưa tái hiện race trên PostgreSQL thật.

### A. Lỗi cần xử lý trước khi nghiệm thu chạy local đầy đủ

1. **Thiếu schema refresh token — ưu tiên cao nhất.** ORM có `AuthRefreshToken` tại `backend/src/persistence/models.py:83`, register/login đều gọi `_create_refresh_token` trong `backend/src/auth/accounts.py`. Nhưng `infra/database/init.sql` và các migration hiện không tạo `auth_refresh_tokens`; API lifespan cũng không gọi `init_db`. Cài mới theo SETUP vì vậy thiếu bảng phục vụ login/register, trừ khi từng được tạo bằng thao tác ngoài quy trình. Test auth dùng `Base.metadata.create_all`, che khuất khoảng trống SQL deployment này. Cần migration có version cho bảng/index/FK, đồng bộ init SQL cho cài mới, test từ schema SQL thay vì chỉ ORM; kiểm tra ledger và backup trước áp dụng vào DB cũ. Chưa xác định schema DB thật trên máy.

2. **Đường snapshot BM25 mặc định không khớp release E5.** Compose mặc định manifest E5 nhưng snapshot ở `/usr/src/app/data/generated/bm25_snapshot.json.gz`; `.env.example` cũng chỉ snapshot này. Đọc artifact local: file đó có 4.405 document, không có physical collection/release ID/fingerprint binding; snapshot trong `backend/artifacts/health_knowledge_e5_v1/` có 3.846 document và binding E5 đầy đủ. Cần chọn snapshot đúng với alias/manifest thực tế, kiểm hash và release sync, không copy đè hoặc đổi alias tùy tiện. Cấu hình `.env` hiệu lực chưa được đọc, nên phát hiện này áp dụng cho mặc định/template và artifact local, chưa khẳng định container hiện đang dùng snapshot sai.

3. **Hostname OCR không khớp.** `backend/docker-compose.yml:41` cố định `OCR_SERVICE_URL=http://ocr-api:18100`; `ocr-paddle-services/compose.yaml:2` đặt service `ocr-paddle-api`, không có alias `ocr-api`. Với hai Compose hiện có, cần dùng cùng DNS hoặc khai báo network alias, đồng thời cho phép cấu hình URL có chủ đích. Kiểm service key/consent và ảnh thật sau đó. Đây là blocker khi bật OCR, không chặn chat nếu OCR tắt. Compose OCR dùng network chung đúng tên; lỗi là DNS dịch vụ.

4. **Docker/runtime trên máy chưa sẵn sàng.** Docker không kết nối được daemon; trong các cổng đã kiểm tra chỉ thấy 11434 (Ollama) đang listen. Chưa biết model Ollama có sẵn hoặc được load. Đây là điều kiện môi trường cần giải quyết trước HTTP E2E, không phải bằng chứng code backend không khởi động được.

### B. Cần sửa trước khi chạy nhiều request/worker thực tế

5. **Refresh rotation chưa atomic.** `backend/src/auth/accounts.py:116` đọc token bằng `.first()`, kiểm `revoked`, rồi cập nhật và tạo token mới; không lock hoặc compare-and-set. Hai transaction có thể cùng đọc token còn hiệu lực và phát hai token con. Cần thao tác consume token atomic/row lock trong transaction và regression hai request đồng thời trên PostgreSQL; test replay tuần tự chưa bao phủ tình huống này.

6. **Idempotency worker chưa chặn chạy đồng thời.** `backend/src/jobs/tasks.py:538` kiểm completed, rồi gọi `mark_task_processing` riêng transaction. `backend/src/memory/store.py:266` cập nhật processing mà không điều kiện pending/claim độc quyền. Hai delivery cùng task có thể cùng gọi `run_chat`; delivery đã processing cũng không bị chặn. Cần atomic claim, owner/lease và phục hồi job bị ngắt, test duplicate delivery đồng thời và worker crash. Đây là rủi ro của nhánh Celery, không chứng minh endpoint chat trực tiếp đang chạy lặp.

### C. Readiness và kiểm thử còn thiếu

7. **Readiness có thể xanh khi chưa đủ phục vụ RAG.** PostgreSQL chỉ `SELECT 1`, không kiểm schema; `corpus_release_sync=None` được chấp nhận vì chỉ từ chối giá trị False; LLM luôn `not_checked`. Khi không có index khởi tạo mà cũng không có snapshot_error, các dependency transport tốt vẫn có thể cho ready. Cần định nghĩa profile tools-only/RAG rõ ràng, kiểm schema/version và corpus bắt buộc cho profile tương ứng; probe model có budget, không để health endpoint gọi inference tốn kém ở mỗi lượt.

8. **Hướng dẫn khởi chạy chưa thống nhất.** SETUP vẫn hướng tải BGE-M3 trong khi infra mặc định E5; standalone embedding Compose không tham gia `internal-network`, nên không tự phục vụ được backend qua DNS `embedding-api` nếu dùng độc lập. Cần chọn một lối khởi chạy chính, đồng bộ model/384 chiều/query-passage prefix và endpoint. Với triển khai LAN/domain, phải đổi NEXT_PUBLIC_API_URL lúc build, CORS và binding/TLS phù hợp; localhost trong browser từ máy khác trỏ tới máy của người dùng đó.

9. **Test frontend còn một lỗi đã nêu ở mục 4.3.** Cần sửa fixture localStorage và bổ sung vòng đời login/refresh/logout trên browser. Build thành công không xác nhận contract backend.

### D. Kết quả kiểm chứng bổ sung

- Bốn lệnh Compose `config --quiet` cho infra/backend/embedding/frontend đều không lỗi. Không có image build hoặc container smoke do daemon không khả dụng.
- `npm run lint --prefix frontend`: exit 0.
- `npm run build --prefix frontend`: exit 0, Next.js 16.4.6, TypeScript và generate 4/4 pages đạt trên host; không phải Docker build.
- `python -m pytest backend/tests/integration -q -p no:cacheprovider` với PYTHONPATH src: **30 passed**, 1 warning Qdrant local không áp dụng payload index. Có TestClient/Qdrant local và stub boundary, không phải backend/DB/Qdrant HTTP deployment thật.
- Không lặp lại 539 unit tests vì source không đổi; kết quả lần khảo sát trước trong cùng chat vẫn là 539 pass.
- Không đọc/in secret, restart, migrate, import, đổi alias hoặc sửa mã. Chỉ bổ sung báo cáo.

**Thứ tự xử lý đề xuất:** schema auth → chọn snapshot/release đúng và thống nhất cấu hình chạy → sửa DNS OCR khi cần → atomic refresh/worker → readiness → HTTP/browser E2E trên dữ liệu cô lập. Sau khi chạy được luồng thật vẫn phải hoàn thiện review corpus và benchmark ở mục 4; chạy được ứng dụng không đồng nghĩa đạt độ an toàn/chất lượng y khoa.

## 9. Tiến độ sửa source — 25/11/2026

Đã bổ sung init SQL và migration `20261125_05_auth_refresh_tokens`, dùng khóa hàng trong refresh rotation, chỉnh mặc định DNS OCR và snapshot E5, sửa fixture localStorage của frontend. Auth + deployment tests 15 passed; frontend 14 passed; Compose backend config, py_compile và git diff --check đạt. Những test này chưa chứng minh khóa đồng thời trên PostgreSQL, migration trên DB cũ, release sync thực tế hoặc OCR runtime. Chưa áp dụng migration, deploy hay restart.

Còn lại: atomic claim và recovery worker; readiness/schema/model; thống nhất hướng dẫn E5 và standalone network; kiểm chứng full unit, PostgreSQL concurrent, migrations mới/cũ, HTTP/browser E2E và corpus alias khi Docker sẵn sàng. File `.env` thực có thể ghi đè mặc định snapshot, cần kiểm tra an toàn trước deploy. Trạng thái **source sửa một phần, chưa deploy, chưa hoàn thành**.

## 10. Tiếp tục sửa source — 25/11/2026

Đã thêm atomic update để claim task pending; delivery đang processing được Celery Ignore để không ghi đè kết quả owner. Readiness kiểm sự tồn tại các cột bảng refresh token và yêu cầu xác minh corpus sync khi embedding bật. Standalone embedding Compose nối internal-network; SETUP chuyển hướng dẫn sang E5. Auth dùng row lock khi rotate. Test nhắm đích: 9 auth/worker và 37 readiness/config/lifecycle đạt; frontend 14/14 đạt ở lượt trước. Compose config và py_compile đạt. Kết quả SQLite không chứng minh cạnh tranh PostgreSQL/Celery thật.

Chưa có recovery tự động khi worker chết trong processing: không tự chạy lại để tránh ghi hội thoại lặp khi kết quả commit chưa rõ. Task có thể kẹt cho tới khi hết hạn; cần reconciliation và operation identity xuyên transaction trước khi cho retry an toàn. Readiness vẫn báo LLM `not_checked`; không coi là kiểm tra model. Docker daemon không khả dụng: chưa chạy migration trên PostgreSQL, E2E, OCR, alias/snapshot runtime, hoặc concurrency PostgreSQL. Các file `.env` thật có thể ghi đè config mẫu. Trạng thái source-ready một phần, chưa deploy.

Kiểm thử cuối sau các thay đổi: toàn bộ `backend/tests/unit backend/tests/integration` đạt **570 passed**, 1 warning Qdrant local, Python 3.13; không tương đương PostgreSQL, Celery broker, Qdrant server hay HTTP deployment. Không có thay đổi runtime.
