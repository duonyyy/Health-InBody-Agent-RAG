"""Recognize explicit preferences; proposals carry no owner or source authority."""
import re

from bodywise_shared.safety.trust import has_untrusted_instruction


def propose_candidates(question: str) -> list[dict[str, str]]:
    candidates = []
    seen = set()
    for sentence in re.split(r"[.!?\n]", question[:4000]):
        sentence = " ".join(sentence.split())
        lowered = sentence.lower()
        kind = None
        if lowered.startswith("tôi thích") and ("câu trả lời" in lowered or "giải thích" in lowered):
            kind = "response_preference"
        elif lowered in {"tôi ăn chay", "mình ăn chay"}:
            kind = "dietary_preference"
        elif lowered.startswith(("tôi thích đi bộ", "tôi thích bơi", "tôi thích tập")):
            kind = "exercise_preference"
        if (kind and 3 <= len(sentence) <= 240 and sentence not in seen
                and not has_untrusted_instruction(sentence)):
            seen.add(sentence)
            candidates.append({"kind": kind, "text": sentence})
        if len(candidates) == 3:
            break
    return candidates
