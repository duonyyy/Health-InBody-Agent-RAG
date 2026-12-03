"""Public Agent description; no process-local provider or budget settings."""
from typing import Any, Dict, Optional

INBODY_AGENT = "InBodyAgent"
LIFESTYLE_AGENT = "LifestyleAgent"
KNOWLEDGE_AGENT = "KnowledgeAgent"

def get_multi_agent_summary(*, runtime_budget: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "domain": "health_inbody",
        "orchestration": "LangGraph three-specialist RAG",
        "entrypoint": "multi_agent_handle",
        "runtime_budget": runtime_budget if runtime_budget is not None else {"available": False},
        "agents": [
            {
                "name": INBODY_AGENT,
                "responsibility": "Calculate BMI and evaluate PBF/visceral fat from text metrics.",
            },
            {
                "name": LIFESTYLE_AGENT,
                "responsibility": "Suggest nutrition and basic exercise plans when the required inputs are available.",
            },
            {
                "name": KNOWLEDGE_AGENT,
                "responsibility": "Retrieve corpus or fresh web context and handle general chat.",
            },
        ],
        "workflow_stages": ["ContextLoader", "IntentRouter", "SafetyGuard", "AnswerComposer"],
        "trace_schema": {
            "agent": "Agent name",
            "action": "Action performed",
            "status": "success | warning | error",
            "summary": "Short human-readable result",
        },
    }
