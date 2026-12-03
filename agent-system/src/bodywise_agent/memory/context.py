"""Render only the owner-checked snapshot supplied by Core; no storage imports."""
import re
import unicodedata
from datetime import datetime, timezone

from bodywise_shared.safety.trust import has_untrusted_instruction


def select_memory_context(question: str, context: dict) -> dict:
    """Select bounded facts from the authorized snapshot without creating facts."""
    if not context.get("available"):
        return {"available": False, "reason": context.get("reason"), "provenance": []}
    selected = dict(context)
    normalized = "".join(c for c in unicodedata.normalize("NFD", question.lower())
                         if not unicodedata.combining(c)).replace("đ", "d")
    recall = any(term in normalized for term in ("nho gi ve toi", "ghi nho cua toi", "so thich cua toi"))
    kinds = {"response_preference"}
    if re.search(r"\b(?:an|dinh duong|thuc don|calo|protein|chay)\b", normalized):
        kinds.add("dietary_preference")
    if re.search(r"\b(?:tap|luyen|gym|boi|chay bo|di bo)\b", normalized):
        kinds.add("exercise_preference")
    facts = []
    for fact in (context.get("confirmed_memory") or [])[:20]:
        if not isinstance(fact, dict) or fact.get("status", "confirmed") != "confirmed":
            continue
        try:
            expires = datetime.fromisoformat(fact["expires_at"].replace("Z", "+00:00"))
            if expires.replace(tzinfo=expires.tzinfo or timezone.utc) <= datetime.now(timezone.utc):
                continue
        except (KeyError, TypeError, ValueError):
            continue
        if has_untrusted_instruction(str(fact.get("text") or "")):
            continue
        if not recall and fact.get("kind") not in kinds:
            continue
        facts.append(dict(fact))
    selected["confirmed_memory"] = facts
    selected["memory_events"] = list(context.get("memory_events") or [])[:6]
    return selected

def answer_memory_question(question: str, context: dict):
    text = "".join(c for c in unicodedata.normalize("NFD", question.lower()) if not unicodedata.combining(c)).replace("đ", "d")
    is_fact = any(x in text for x in ("nho gi ve toi", "ghi nho cua toi", "so thich cua toi"))
    is_event = bool(re.search(r"\b(?:ke hoach lan truoc|ke hoach cu|check-in gan nhat|check in gan nhat)\b", text))
    if not (is_fact or is_event):
        return None
    if not context.get("available"):
        return "Mình chưa có dữ liệu đã được bạn đồng ý và xác nhận để nhắc lại."
    lines = []
    if is_fact:
        for fact in context.get("confirmed_memory") or []:
            lines.append(f"• {fact['text']} (bạn xác nhận {fact['confirmed_at'][:10]}; hết hạn {fact['expires_at'][:10]}).")
    if is_event:
        for event in context.get("memory_events") or []:
            date = event["occurred_at"][:10]
            if event["type"] == "plan":
                label = "đang áp dụng cho mục tiêu hiện tại" if event["valid_for_current_goal"] else "lịch sử, không tự áp dụng lại"
                lines.append(f"• Kế hoạch {date} ({label}): {event['summary']}")
            else:
                lines.append(f"• Check-in {date}: mức tuân thủ {event['adherence']}, năng lượng {event['energy_level']}, giấc ngủ {event['sleep_quality']}. Đây là thông tin bạn tự báo cáo.")
    return "\n".join(lines) if lines else "Mình chưa có ghi nhớ đã xác nhận hoặc sự kiện còn trong thời hạn tra cứu cho yêu cầu này."
