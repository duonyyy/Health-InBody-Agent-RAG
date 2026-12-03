"""Candidate extraction is deterministic, bounded and never writes storage."""
from bodywise_agent.memory.proposals import propose_candidates


def test_candidates_are_exact_excerpts_with_only_kind_and_text():
    assert propose_candidates("Tôi ăn chay. Tôi thích đi bộ.") == [
        {"kind": "dietary_preference", "text": "Tôi ăn chay"},
        {"kind": "exercise_preference", "text": "Tôi thích đi bộ"},
    ]


def test_candidates_do_not_infer_medical_history_or_measurements():
    assert propose_candidates("Tôi bị tiểu đường. Tôi nặng 72kg.") == []


def test_candidates_are_unique_and_bounded():
    candidates = propose_candidates("Tôi ăn chay. " * 20 + "Tôi thích tập yoga.")
    assert len(candidates) == 2
    assert len(propose_candidates("Tôi thích đi bộ. Tôi thích bơi. Tôi thích tập yoga. Tôi ăn chay.")) == 3
