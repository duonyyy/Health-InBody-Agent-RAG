# Kiểm tra RAG và evidence — 25/11/2026

## Kết luận

Câu hỏi “Tôi bị tiểu đường có nên tập luyện?” truy xuất được tài liệu, nhưng không có citation vì các tài liệu chưa có review y khoa xác minh. Đây là safety gate đang hoạt động, không phải bằng chứng corpus không có tài liệu. Không hạ gate hay tự cấp nhãn review.

## Bằng chứng runtime

- Qdrant alias phục vụ `health_knowledge_e5_v1`: 3.846 points, trong đó 23 points `medical_safety`. Registry Agent mount có 0 reviewer và 0 hồ sơ review.
- Retrieval trực tiếp với filter `medical_safety`, dùng snapshot/release hiện tại: câu tiểu đường lấy 5 đoạn. Các đoạn được chuẩn hóa thành `unverified_legacy`; gồm tài liệu về bệnh nền, an toàn chung, hội chứng chuyển hóa và mục tiêu giảm cân. Một số đoạn không trả lời trực tiếp câu hỏi, trùng document ở các chunk khác nhau. Đây là kiểm tra 5 mẫu query có filter, không phải đo Recall@5 hay relevance đã gán nhãn.
- Core HTTP, token tổng hợp, 6 câu: PBF `ok`, supported, 3 citation/2 claim links (2.129 ms); SMM `ok` nhưng evidence insufficient, 0 citation (2.726 ms); tiểu đường, tăng huyết áp, thuốc đều `medical_caution`, retrieval ok, evidence insufficient/0 citation (96–101 ms); đau ngực khó thở `urgent_safety` (5 ms). Mỗi case một lượt, không phải P95.
- SMM: trace retrieval thành công 5 đoạn, composer sinh output, critic từ chối claim không đủ hỗ trợ và trả lời thiếu bằng chứng. Chưa có nhãn độc lập để kết luận critic sai hoặc nới guard.
- Frontend container đã khởi động; `GET /` trả 200 trên 127.0.0.1:3000. Các URL `/login`, `/register` trả 404; frontend hiện chỉ có page route `/`. Chưa kiểm tra giao diện đăng nhập/đăng ký, history, hai user trên browser; không coi HTTP 200 là E2E.

## Sửa sai kết quả benchmark

`agent-system/evals/run_benchmark.py` từng công bố precision 100% khi không có citation; coi citation có ID/title là đúng, và dùng verdict của chính hệ thống làm tỷ lệ claim được hỗ trợ. Đã trả `null`/`not_evaluated_independently` cho hai chỉ số; chỉ in số lượng structural/self-reported. Bộ retrieval cũ dùng content type/keyword và mặc định top-1 khớp type là relevant, do đó các số này giờ gắn nhãn proxy; recall, strict relevance, MRR trả null cho đến khi có nhãn document-level độc lập. Không chạy script cũ trên DB thật vì nó tự đăng ký user benchmark và ghi đè benchmark_results.json.

Regression: 49 test harness, provenance và benchmark integrity đạt. Thay đổi chỉ ở script eval và test, không thay đổi image/service Agent và không cần restart. Không có ground truth y khoa độc lập hoặc bộ gán nhãn document-level nên chưa đo citation precision, Recall@5, MRR hay kết luận chất lượng y khoa.

## Việc còn lại

Cần reviewer chuyên môn xác minh nội dung, scope, phiên bản/hash và tạo registry thật; quyết định bổ sung nguồn và phát hành corpus version mới chỉ sau quy trình staging/blue-green. Cần tạo bộ nhãn document-level và đánh giá claim/citation độc lập trước khi so với quality gate. Tiếp tục E2E frontend với tài khoản thử cô lập, kiểm ownership/history và side effects thật; chưa xác minh đăng nhập hoặc isolation qua browser.
