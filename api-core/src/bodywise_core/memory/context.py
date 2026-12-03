"""Bounded, dated personal events; never shared medical evidence."""
import json
from datetime import timedelta

from bodywise_shared.safety.trust import has_untrusted_instruction


def event_context(db, user, active_goal) -> list[dict]:
    from bodywise_core.persistence.models import PersonalizedPlan, CheckIn
    from bodywise_core.memory.store import now
    result = []
    plans = db.query(PersonalizedPlan).filter(
        PersonalizedPlan.user_id == user.id, PersonalizedPlan.status.in_(["active", "archived"]),
        PersonalizedPlan.created_at >= now() - timedelta(days=90),
    ).order_by(PersonalizedPlan.created_at.desc()).limit(3).all()
    for plan in plans:
        content = json.dumps(plan.content, ensure_ascii=False)
        if has_untrusted_instruction(content):
            continue
        current = plan.status == "active" and (active_goal is not None and plan.goal_version == active_goal.version)
        result.append({"type": "plan", "source_id": str(plan.id), "occurred_at": plan.created_at.isoformat(),
                       "status": plan.status, "valid_for_current_goal": current,
                       "summary": content[:1000], "goal_version": plan.goal_version})
    rows = db.query(CheckIn).filter(CheckIn.user_id == user.id, CheckIn.checked_at >= now() - timedelta(days=30)).order_by(
        CheckIn.checked_at.desc()).limit(3).all()
    for item in rows:
        result.append({"type": "check_in", "source_id": str(item.id), "occurred_at": item.checked_at.isoformat(),
                       "status": "user_reported", "adherence": item.adherence, "energy_level": item.energy_level,
                       "sleep_quality": item.sleep_quality, "soreness": item.soreness,
                       "risk_at_event": (item.safety_result or {}).get("risk_level")})
    return result
