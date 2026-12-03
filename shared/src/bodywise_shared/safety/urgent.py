"""Emergency guidance independent of graph, providers, queue and database."""


def urgent_answer() -> str:
    return (
        "Các dấu hiệu bạn mô tả có thể cần được đánh giá y tế khẩn cấp. "
        "Hãy dừng tập ngay, nghỉ ở nơi an toàn và liên hệ cơ sở cấp cứu/y tế gần nhất. "
        "Nếu triệu chứng đang tiếp diễn, nặng lên hoặc bạn ở một mình, hãy nhờ người khác hỗ trợ; "
        "không tự tiếp tục tập hoặc tự lái xe khi đang choáng, đau ngực hay khó thở. "
        "Thông tin này chỉ nhằm cảnh báo an toàn, không phải chẩn đoán."
    )


def urgent_response(safety: dict) -> dict:
    return {
        "role": "assistant", "content": urgent_answer(), "status": "ok",
        "fast_path": "urgent_safety", "retrieval_status": None,
        "selected_agents": [], "selected_capabilities": [],
        "agent_trace": [{"agent": "SafetyGuard", "action": "urgent_safety_fast_path",
                         "status": "success", "summary": "Returned deterministic urgent guidance."}],
        "tool_results": [], "retrieved_docs": [], "evidence": [], "claim_evidence_links": [],
        "evidence_status": "not_required", "errors": [], "safety_result": safety,
        "limitations": ["Đây là cảnh báo an toàn khẩn cấp, không phải chẩn đoán y khoa."],
        "personalization_used": {"available": False, "reason": "skipped_urgent", "provenance": []},
    }
