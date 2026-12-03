"""api-core/tests/unit/test_health_input_validation.py: tests grouped by execution owner; original assertions retained."""
import pytest
from bodywise_agent.agents import graph
from bodywise_agent.agents.parsing import extract_height_cm, extract_pbf, extract_weight_kg

def forbidden(*args, **kwargs):
    pytest.fail("Invalid input or urgent safety must not reach storage/provider/queue")

@pytest.mark.parametrize("extract, text, expected", [
    (extract_weight_kg, "-72kg", -72),
    (extract_weight_kg, "−72kg", -72),
    (extract_height_cm, "-170cm", -170),
    (extract_height_cm, "-1m70", -170),
    (extract_height_cm, "170cm", 170),
    (extract_height_cm, "2cm", 2),
    (extract_pbf, "PBF -1%", -1),
])
def test_metric_parser_preserves_sign_and_explicit_unit(extract, text, expected):
    assert extract(text) == expected

@pytest.mark.parametrize("text", ["Tôi muốn giảm 2kg", "Tôi đã giảm -2kg", "Mục tiêu giảm 2kg",
                                 "Mục tiêu 60kg", "Mục tiêu cân nặng là 60kg", "Trước đây tôi nặng 80kg"])
def test_weight_change_is_not_current_weight(text):
    assert extract_weight_kg(text) is None

def test_explicit_current_weight_is_kept_separate_from_history_and_goal():
    assert extract_weight_kg("Trước đây tôi nặng 80kg, hiện tại 72kg, mục tiêu 65kg") == 72

@pytest.mark.parametrize("field, value", [("PBF", 0), ("mỡ nội tạng", 0)])
def test_zero_is_valid_for_metrics_whose_schema_allows_zero(field, value):
    from bodywise_agent.health.validation import validate_health_input
    validate_health_input(f"{field} {value}")

def test_invalid_explicit_value_never_falls_back_to_saved_measurement(monkeypatch):
    from bodywise_agent.health.validation import InvalidHealthInput
    monkeypatch.setattr(graph, "hybrid_search", forbidden)
    monkeypatch.setattr(graph, "openai_chat_complete", forbidden)
    with pytest.raises(InvalidHealthInput):
        graph.multi_agent_handle("BMI -72kg, 170cm", user_profile={
            "available": True, "latest_confirmed_measurement": {"weight_kg": 72, "height_cm": 170}})

@pytest.mark.parametrize("text", ["Tôi nặng 70kg hoặc 72kg, tính BMI", "Tôi nặng 70-72kg, cao 170cm"])
def test_ambiguous_current_measurement_requests_clarification(text):
    from bodywise_agent.health.validation import InvalidHealthInput, validate_health_input
    with pytest.raises(InvalidHealthInput, match="xác nhận"):
        validate_health_input(text)

def test_missing_height_does_not_invent_bmi():
    assert graph._try_inbody_fast_path({"question": "Tính BMI, tôi nặng 72kg"}) is None
