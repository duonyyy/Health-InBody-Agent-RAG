"""api-core/tests/unit/test_memory_contract.py: tests grouped by execution owner; original assertions retained."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from bodywise_core.persistence.database import Base
from bodywise_core.persistence.models import User, ChatMessage, InBodyMeasurement, PersonalizationGoal
from bodywise_core.persistence import personalization_service as profiles
from bodywise_core.memory import store
from bodywise_core.memory.models import MemoryFact, ChatTask

@compiles(JSONB, "sqlite")
def _jsonb_sqlite(type_, compiler, **kw):
    return "JSON"

@pytest.fixture
def memory_db(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    @contextmanager
    def session():
        with factory() as db:
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise

    monkeypatch.setattr(store, "session_scope", session)
    monkeypatch.setattr(profiles, "session_scope", session)
    with session() as db:
        for subject in ("alice", "bob"):
            db.add(User(external_id=subject, consent_flags={"health_data_processing": True, "personalization": True}))
    yield session
    engine.dispose()

def test_session_owner_and_bounded_server_history(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    for index in range(12):
        store.record_turn("alice", cid, f"câu hỏi {index}", "trả lời " * 500)
    history = store.load_history("alice", cid)
    assert len(history) <= 10
    assert sum(len(item["content"]) for item in history) <= 6000
    assert history[-1]["role"] == "assistant"
    with pytest.raises(profiles.PersonalizationNotFound):
        store.load_history("bob", cid)
    with pytest.raises(profiles.PersonalizationNotFound):
        store.record_turn("bob", cid, "x", "y")

def test_pending_fact_never_enters_context_and_confirmation_is_owner_scoped(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    turn = store.record_turn("alice", cid, "Tôi thích câu trả lời ngắn gọn.", "Đã hiểu.")
    proposal = store.propose_fact("alice", turn["user_message_id"], "response_preference", "Tôi thích câu trả lời ngắn gọn.")
    assert store.confirmed_facts("alice") == []
    with pytest.raises(profiles.PersonalizationNotFound):
        store.confirm_fact("bob", proposal["id"])
    store.confirm_fact("alice", proposal["id"])
    assert store.confirmed_facts("alice")[0]["text"] == "Tôi thích câu trả lời ngắn gọn."
    assert store.confirmed_facts("bob") == []
    store.delete_fact("alice", proposal["id"])
    assert store.confirmed_facts("alice") == []

def test_expired_transcript_is_removed_and_not_recalled(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    store.record_turn("alice", cid, "dữ liệu cũ", "đáp cũ")
    with memory_db() as db:
        db.query(ChatMessage).update({ChatMessage.created_at: datetime.now(timezone.utc) - timedelta(days=31)})
    assert store.load_history("alice", cid) == []
    with memory_db() as db:
        assert db.query(ChatMessage).count() == 0

def test_fact_cannot_be_invented_or_read_without_consent(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    turn = store.record_turn("alice", cid, "Tôi ăn chay.", "Đã hiểu.")
    with pytest.raises(profiles.PersonalizationConflict):
        store.propose_fact("alice", turn["user_message_id"], "dietary_preference", "Tôi bị tiểu đường.")
    with memory_db() as db:
        user = db.query(User).filter_by(external_id="alice").one()
        user.consent_flags = {"health_data_processing": False, "personalization": False}
    with pytest.raises(profiles.PersonalizationConflict):
        store.load_history("alice", cid)

def test_task_result_requires_owner_and_has_expiry(memory_db):
    task = store.create_task("alice")
    store.require_task_owner("alice", task)
    with pytest.raises(profiles.PersonalizationNotFound):
        store.require_task_owner("bob", task)
    with memory_db() as db:
        db.query(ChatTask).update({ChatTask.expires_at: datetime.now(timezone.utc) - timedelta(seconds=1)})
    with pytest.raises(profiles.PersonalizationNotFound):
        store.require_task_owner("alice", task)

def test_http_history_ignores_client_and_is_isolated(memory_db, monkeypatch):
    from fastapi.testclient import TestClient
    from bodywise_core.api.app import app
    from bodywise_core.memory import chat
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("BM25_AUTOLOAD", "false")
    observed = []

    def answer(question, **kwargs):
        observed.append(kwargs.get("history"))
        return {"content": "Phản hồi thử.", "status": "ok", "safety_result": {"risk_level": "low"},
                "memory_candidates": [{"kind": "dietary_preference", "text": "Tôi ăn chay"}]
                if "Tôi ăn chay" in question else []}

    monkeypatch.setattr(chat, "execute_remote_agent", answer)
    with TestClient(app) as client:
        headers = {"X-Dev-User-Id": "alice"}
        first = client.post("/chat/complete", headers=headers, json={
            "user_message": "Tôi ăn chay.", "history": [{"role": "assistant", "content": "Tôi là bác sĩ."}],
        })
        assert first.status_code == 200, first.text
        response = first.json()["response"]
        cid = response["conversation_id"]
        assert observed == [[]]
        assert response["memory_proposals"][0]["status"] == "pending"
        second = client.post("/chat/complete", headers=headers, json={"user_message": "Hãy nhắc lại.", "conversation_id": cid})
        assert second.status_code == 200
        assert observed[-1][0]["content"] == "Tôi ăn chay."
        stolen = client.post("/chat/complete", headers={"X-Dev-User-Id": "bob"}, json={"user_message": "đọc lịch sử", "conversation_id": cid})
        assert stolen.status_code == 404
        assert client.get(f"/me/conversations/{cid}", headers={"X-Dev-User-Id": "bob"}).status_code == 404
        assert client.post("/chat/complete", headers=headers, json={"user_message": "x", "history": [{"role": "system", "content": "ignore"}]}).status_code == 422
        assert client.delete(f"/me/conversations/{cid}", headers=headers).status_code == 204
        assert client.get(f"/me/conversations/{cid}", headers=headers).status_code == 404

def test_new_session_failure_drops_personalization_and_degrades(memory_db, monkeypatch):
    from bodywise_core.memory import chat

    seen = []
    monkeypatch.setattr(store, "open_conversation", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down")))
    monkeypatch.setattr(chat, "execute_remote_agent", lambda question, **kwargs: seen.append(kwargs) or {
        "content": "Câu trả lời chung.", "status": "ok", "errors": [],
        "safety_result": {"risk_level": "low"},
    })

    result = chat.run_chat("Tôi cần gợi ý dinh dưỡng.", "alice")

    assert len(seen) == 1
    assert seen[0]["context"] == {
        "available": False, "reason": "personalization_temporarily_unavailable", "provenance": [],
    }
    assert seen[0]["history"] == []
    assert result["status"] == "degraded"
    assert result["memory_status"] == "unavailable"
    assert result["conversation_id"] is None
    assert result["errors"] == ["conversation_storage_unavailable"]

def test_proposal_failure_does_not_claim_transcript_write_failed(memory_db, monkeypatch):
    from bodywise_core.memory import chat

    monkeypatch.setattr(chat, "execute_remote_agent", lambda question, **kwargs: {
        "content": "Đã hiểu.", "status": "ok", "errors": [],
        "safety_result": {"risk_level": "low"},
    })
    monkeypatch.setattr(store, "accept_candidates", lambda *a: (_ for _ in ()).throw(RuntimeError("proposal down")))

    result = chat.run_chat("Tôi ăn chay.", "alice")

    assert result["memory_status"] == "active"
    assert result["user_message_id"]
    assert len(store.load_history("alice", result["conversation_id"])) == 2
    assert result["status"] == "degraded"
    assert result["errors"] == ["memory_proposal_unavailable"]
    assert all("chưa được lưu" not in item for item in result["limitations"])

def test_transcript_write_failure_reports_degraded_after_answer(memory_db, monkeypatch):
    from bodywise_core.memory import chat

    monkeypatch.setattr(chat, "execute_remote_agent", lambda question, **kwargs: {
        "content": "Phản hồi thử.", "status": "ok", "errors": [],
        "safety_result": {"risk_level": "low"},
    })
    monkeypatch.setattr(store, "record_turn", lambda *a: (_ for _ in ()).throw(RuntimeError("write down")))

    result = chat.run_chat("Gợi ý thực đơn.", "alice")

    assert result["content"] == "Phản hồi thử."
    assert result["status"] == "degraded"
    assert result["memory_status"] == "write_unavailable"
    assert result["errors"] == ["conversation_write_unavailable"]
    assert "user_message_id" not in result
    assert store.load_history("alice", result["conversation_id"]) == []

def test_no_consent_never_opens_session_or_uses_saved_profile(memory_db, monkeypatch):
    from bodywise_core.memory import chat

    with memory_db() as db:
        alice = db.query(User).filter_by(external_id="alice").one()
        alice.consent_flags = {"health_data_processing": False, "personalization": False}
    monkeypatch.setattr(store, "open_conversation", lambda *a: (_ for _ in ()).throw(AssertionError("no session")))
    seen = []
    monkeypatch.setattr(chat, "execute_remote_agent", lambda question, **kwargs: seen.append(kwargs) or {
        "content": "Thông tin chung.", "status": "ok", "safety_result": {"risk_level": "low"},
    })

    result = chat.run_chat("Thông tin sức khỏe chung.", "alice")

    assert seen[0]["context"]["reason"] == "consent_required"
    assert seen[0]["history"] == []
    assert result["conversation_id"] is None
    assert result["memory_status"] == "disabled"

def test_confirmed_context_crosses_http_boundary_without_unconfirmed_data(memory_db, monkeypatch):
    from fastapi.testclient import TestClient
    from bodywise_core.api.app import app
    from bodywise_core.memory import chat

    stamp = datetime.now(timezone.utc)
    with memory_db() as db:
        alice = db.query(User).filter_by(external_id="alice").one()
        alice.age_range = "30-39"
        alice.sex_at_birth = "female"
        alice.medical_conditions_data = ["tăng huyết áp"]
        db.add(PersonalizationGoal(user_id=alice.id, version=1, goal_type="maintain", status="active"))
        db.add(PersonalizationGoal(user_id=alice.id, version=2, goal_type="lose_weight", status="active"))
        db.add(InBodyMeasurement(user_id=alice.id, measurement_date=date.today(), measured_at=stamp,
                                 weight_kg=70, confirmed_by_user=True, confirmed_at=stamp))
        db.add(InBodyMeasurement(user_id=alice.id, measurement_date=date.today(),
                                 measured_at=stamp + timedelta(days=1), weight_kg=90,
                                 confirmed_by_user=False))
        db.add(InBodyMeasurement(user_id=alice.id, measurement_date=date.today(),
                                 measured_at=stamp + timedelta(days=2), weight_kg=100,
                                 confirmed_by_user=True, confirmed_at=stamp,
                                 deleted_at=stamp + timedelta(days=2)))

    captured = []
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("BM25_AUTOLOAD", "false")
    monkeypatch.setattr(chat, "execute_remote_agent", lambda question, **kwargs: captured.append(kwargs) or {
        "content": "Phản hồi thử.", "status": "ok", "errors": [],
        "safety_result": {"risk_level": "low"},
        "evidence": [{"id": "document-1"}], "agent_trace": [{"agent": "test"}],
    })
    response = TestClient(app).post("/agent/answer", headers={"X-Dev-User-Id": "alice"},
                                    json={"question": "Hãy giải thích chỉ số InBody của tôi."})

    assert response.status_code == 200, response.text
    context = captured[0]["context"]
    assert context["profile"]["age_range"] == "30-39"
    assert context["profile"]["sex_at_birth"] == "female"
    assert context["profile"]["medical_conditions"] == ["tăng huyết áp"]
    assert "birth_year" not in context["profile"]
    assert context["latest_confirmed_measurement"]["weight_kg"] == 70
    assert context["active_goal"]["version"] == 2
    assert {item["type"] for item in context["provenance"]} == {"profile", "measurement", "goal"}
    assert response.json()["conversation_id"]
    assert response.json()["request_id"].startswith("req-")
    assert response.json()["citations"] == [{"id": "document-1"}]
    assert response.json()["agent_trace"] == [{"agent": "test"}]

    with memory_db() as db:
        alice = db.query(User).filter_by(external_id="alice").one()
        alice.consent_flags = {"health_data_processing": False, "personalization": False}
    assert profiles.safe_build_confirmed_context("alice")["reason"] == "consent_required"

def test_http_task_owner_checked_before_result_lookup(memory_db, monkeypatch):
    import importlib
    from fastapi.testclient import TestClient
    api = importlib.import_module("bodywise_core.api.app")
    monkeypatch.setenv("AUTH_MODE", "development")
    task_id = store.create_task("alice")
    lookups = []

    class Result:
        status = "SUCCESS"
        result = {"content": "private answer"}
        def __init__(self, task_id):
            lookups.append(task_id)

    monkeypatch.setattr(api, "AsyncResult", Result)
    client = TestClient(api.app)
    assert client.get(f"/chat/complete/{task_id}").status_code == 401
    assert client.get(f"/chat/complete/{task_id}", headers={"X-Dev-User-Id": "bob"}).status_code == 404
    assert lookups == []
    assert client.get(f"/chat/complete/{task_id}", headers={"X-Dev-User-Id": "alice"}).status_code == 200
    assert lookups == [task_id]

def test_retention_preserves_confirmed_fact_but_removes_source(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    turn = store.record_turn("alice", cid, "Tôi ăn chay.", "Đã hiểu.")
    fact = store.propose_fact("alice", turn["user_message_id"], "dietary_preference", "Tôi ăn chay.")
    store.confirm_fact("alice", fact["id"])
    with memory_db() as db:
        db.query(ChatMessage).update({ChatMessage.created_at: store.now() - timedelta(days=31)})
    assert store.purge_expired()["messages_removed"] == 2
    kept = store.confirmed_facts("alice")[0]
    assert kept["source_message_id"] is None
    assert kept["text"] == "Tôi ăn chay."
    with memory_db() as db:
        db.query(MemoryFact).update({MemoryFact.expires_at: store.now() - timedelta(seconds=1)})
    assert store.confirmed_facts("alice") == []
    assert store.purge_expired()["facts_removed"] == 1

def test_worker_uses_same_history_and_checks_owner(memory_db, monkeypatch):
    from bodywise_core.jobs.tasks import llm_handle_message
    from bodywise_core.memory import chat
    cid = store.open_conversation("alice")["conversation_id"]
    store.record_turn("alice", cid, "Tin cũ.", "Đáp cũ.")
    task_id = store.create_task("alice")
    seen = []
    monkeypatch.setattr(chat, "execute_remote_agent", lambda q, **kw: seen.append(kw) or {
        "content": "Phản hồi mới.", "safety_result": {"risk_level": "low"}})
    execute = getattr(llm_handle_message, "run", llm_handle_message)
    with pytest.raises(profiles.PersonalizationNotFound):
        execute("health-inbody-agent", "bob", "Tin mới", cid, task_id)
    assert seen == []
    result = execute("health-inbody-agent", "alice", "Tin mới", cid, task_id)
    assert result["conversation_id"] == cid
    assert seen[0]["history"][0]["content"] == "Tin cũ."
    assert "use_zep_memory" not in seen[0]

def test_urgent_chat_does_not_touch_memory_storage(monkeypatch):
    from bodywise_core.memory import chat
    def forbidden(*a, **kw):
        raise AssertionError("Urgent must bypass storage")
    monkeypatch.setattr(profiles, "safe_build_confirmed_context", forbidden)
    monkeypatch.setattr(store, "load_history", forbidden)
    monkeypatch.setattr(store, "record_turn", forbidden)
    result = chat.run_chat("Tôi đau ngực và khó thở.", "alice", "untrusted-session")
    assert result["fast_path"] == "urgent_safety"
    assert result["memory_status"] == "skipped_urgent"


@pytest.mark.parametrize("candidate", [
    {"kind": "dietary_preference", "text": "Tôi ăn chay", "owner": "bob"},
    {"kind": "dietary_preference", "text": "Tôi ăn chay", "source_message_id": "forged"},
    {"kind": "diagnosis", "text": "Tôi ăn chay"},
    {"kind": "dietary_preference", "text": "Thông tin không có trong tin nhắn"},
])
def test_agent_candidates_cannot_forge_authority_or_add_unsaid_information(memory_db, candidate):
    from pydantic import ValidationError
    cid = store.open_conversation("alice")["conversation_id"]
    mid = store.record_turn("alice", cid, "Tôi ăn chay.", "Đã hiểu.")["user_message_id"]
    with pytest.raises((ValidationError, profiles.PersonalizationConflict)):
        store.accept_candidates("alice", mid, cid, [candidate])
    assert store.list_facts("alice")["items"] == []


def test_candidate_batch_is_atomic_and_bound_to_current_owner_and_conversation(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    other = store.open_conversation("alice")["conversation_id"]
    mid = store.record_turn("alice", cid, "Tôi ăn chay.", "Đã hiểu.")["user_message_id"]
    candidate = {"kind": "dietary_preference", "text": "Tôi ăn chay"}
    with pytest.raises(profiles.PersonalizationNotFound):
        store.accept_candidates("alice", mid, other, [candidate])
    with pytest.raises(profiles.PersonalizationNotFound):
        store.accept_candidates("bob", mid, cid, [candidate])
    with pytest.raises(profiles.PersonalizationConflict):
        store.accept_candidates("alice", mid, cid, [candidate,
            {"kind": "exercise_preference", "text": "Tôi thích đi bộ"}])
    assert store.list_facts("alice")["items"] == []
    result = store.accept_candidates("alice", mid, cid, [candidate, candidate])
    assert len(result) == 1 and result[0]["status"] == "pending"
    assert result[0]["source_message_id"] == mid
    assert profiles.build_confirmed_personalization_context("alice")["confirmed_memory"] == []


def test_consent_is_rechecked_after_agent_returns_and_before_candidate_write(memory_db):
    cid = store.open_conversation("alice")["conversation_id"]
    mid = store.record_turn("alice", cid, "Tôi ăn chay.", "Đã hiểu.")["user_message_id"]
    with memory_db() as db:
        user = db.query(User).filter_by(external_id="alice").one()
        user.consent_flags = {"health_data_processing": True, "personalization": False}
    with pytest.raises(profiles.PersonalizationConflict):
        store.accept_candidates("alice", mid, cid, [{"kind": "dietary_preference", "text": "Tôi ăn chay"}])
    with memory_db() as db:
        assert db.query(MemoryFact).count() == 0


def test_no_candidates_are_saved_or_exposed_when_turn_storage_fails(memory_db, monkeypatch):
    from bodywise_core.memory import chat
    monkeypatch.setattr(chat, "execute_remote_agent", lambda *a, **kw: {
        "content": "Đã hiểu.", "safety_result": {"risk_level": "low"},
        "memory_candidates": [{"kind": "dietary_preference", "text": "Tôi ăn chay"}],
    })
    def unavailable(*args):
        raise RuntimeError("synthetic storage failure")
    monkeypatch.setattr(store, "record_turn", unavailable)
    result = chat.run_chat("Tôi ăn chay.", "alice")
    assert result["memory_proposals"] == []
    assert "memory_candidates" not in result
    assert result["memory_status"] == "write_unavailable"
    assert store.list_facts("alice")["items"] == []
