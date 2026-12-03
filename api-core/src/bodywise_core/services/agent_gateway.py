"""Core-to-Agent transport. No client history, credentials, or retries cross this boundary."""
import os
import time
from typing import Any

import requests

from bodywise_shared.runtime.http import create_pooled_session
from bodywise_shared.safety.medical import check_medical_safety
from bodywise_shared.history import bounded_history


def execute_remote_agent(question: str, *, subject: str, history: list,
                         context: dict, conversation_id: str,
                         deadline_monotonic: float, request_id: str) -> dict:
    remaining = deadline_monotonic - time.monotonic()
    key = os.getenv("AGENT_SERVICE_KEY", "").strip()
    try:
        if len(key) < 32 or remaining <= 0:
            raise ValueError("Agent unavailable")
        # A monotonic timestamp is process-local; transmit remaining duration only.
        with create_pooled_session() as session:
            response = session.post(
                os.getenv("AGENT_SERVICE_URL", "http://health-agent:8100").rstrip("/") + "/internal/v1/answer",
                headers={"X-Agent-Service-Key": key},
                json={"question": question, "subject": subject, "history": bounded_history(history),
                      "context": context, "conversation_id": conversation_id,
                      "timeout_seconds": min(55.0, remaining), "request_id": request_id},
                timeout=max(0.001, remaining), allow_redirects=False,
            )
            response.raise_for_status()
            result: Any = response.json()
        if (not isinstance(result, dict) or not isinstance(result.get("content"), str)
                or not result["content"].strip() or result.get("status") not in {"ok", "degraded", "error"}
                or not isinstance(result.get("safety_result"), dict)):
            raise ValueError("Invalid agent contract")
        return result
    except (requests.RequestException, ValueError):
        # Never leak upstream text, key, question or health records into logs/errors.
        profile = context.get("profile") or {}
        conditions = profile.get("medical_conditions") or []
        if isinstance(conditions, str):
            conditions = [item.strip() for item in conditions.split(",") if item.strip()]
        safety = check_medical_safety(question, conditions)
        action = safety.get("recommended_action") if safety.get("risk_level") != "low" else None
        return {"role": "assistant", "content": "Dịch vụ trợ lý tạm thời không khả dụng. Vui lòng thử lại sau."
                + ("\n\n" + action if action else ""), "status": "degraded",
                "safety_result": safety, "errors": ["agent_service_unavailable"],
                "fast_path": None, "evidence": [], "agent_trace": [], "tool_results": [],
                "selected_agents": [], "retrieved_docs": [], "claim_evidence_links": [],
                "evidence_status": "insufficient", "limitations": ["Chưa thể xử lý câu hỏi qua dịch vụ trợ lý."]}
