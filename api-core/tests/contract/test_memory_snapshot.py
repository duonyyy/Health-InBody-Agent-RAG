"""api-core/tests/unit/test_memory_contract.py: tests grouped by execution owner; original assertions retained."""
from contextlib import contextmanager
from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from bodywise_core.persistence.database import Base
from bodywise_core.persistence.models import User
from bodywise_core.persistence import personalization_service as profiles
from bodywise_core.memory import store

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

def test_event_memory_has_owner_time_and_validity(memory_db):
    from bodywise_core.persistence.models import PersonalizedPlan, CheckIn
    from bodywise_core.memory.context import event_context
    from bodywise_agent.memory.context import answer_memory_question
    with memory_db() as db:
        alice = db.query(User).filter_by(external_id="alice").one()
        bob = db.query(User).filter_by(external_id="bob").one()
        for user in (alice, bob):
            db.add(PersonalizedPlan(user_id=user.id, version=1, status="archived", input_snapshot={},
                measurement_ids=[], evidence_ids=[], citations=[], safety_result={}, content={"note": user.external_id},
                created_at=datetime.now(timezone.utc)))
            db.add(CheckIn(user_id=user.id, checked_at=datetime.now(timezone.utc), adherence=3, symptoms=[], safety_result={}))
        db.flush()
        events = event_context(db, alice, None)
        assert len(events) == 2
        assert "bob" not in str(events)
        assert events[0]["valid_for_current_goal"] is False
        assert all(item["source_id"] and item["occurred_at"] for item in events)
        answer = answer_memory_question("Kế hoạch lần trước của tôi?", {"available": True, "memory_events": events})
        assert "không tự áp dụng lại" in answer
