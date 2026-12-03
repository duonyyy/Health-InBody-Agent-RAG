# Memory trong Agent

Agent chỉ nhận snapshot đã kiểm owner/consent/retention từ Core. Không kết nối
PostgreSQL nghiệp vụ, không lưu fact và không tự xác nhận thông tin.

- `context.py`: chọn fact đã xác nhận còn hạn, dựng câu trả lời nhắc lại và context.
- `proposals.py`: nhận diện sở thích được nói rõ; trả tối đa 3 trích đoạn nguyên văn.

`memory_candidates` là đề xuất chưa lưu, chỉ chứa `kind`/`text`. Core gắn với
tin nhắn và hội thoại mà Core vừa lưu, kiểm lại consent và nguồn, rồi trả fact
`pending` qua trường công khai `memory_proposals`. Người dùng vẫn phải xác nhận.
Urgent không truy cập bộ nhớ; không thêm LLM call cho greeting/BMI.
