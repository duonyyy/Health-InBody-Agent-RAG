"""Agent capability identifiers and process-local execution policy."""

import os
from typing import Dict, Any
from bodywise_shared.contracts.agent import (
    INBODY_AGENT, LIFESTYLE_AGENT, KNOWLEDGE_AGENT,
    get_multi_agent_summary as _public_summary,
)

RAG_AGENT = "RAGAgent"
NUTRITION_AGENT = "NutritionAgent"
TRAINING_AGENT = "TrainingAgent"
WEB_SEARCH_AGENT = "WebSearchAgent"
GENERAL_CHAT_AGENT = "GeneralChatAgent"
SAFETY_AGENT = "SafetyAgent"
RESPONSE_COMPOSER_AGENT = "ResponseComposerAgent"
SUPERVISOR_AGENT = "SupervisorAgent"
PERSONALIZATION_CONTEXT_AGENT = "PersonalizationContextAgent"

# Public specialist groups. The older names below remain internal capability IDs
# so routing, retrieval filters and tool behavior keep their existing semantics.
SPECIALIST_BY_CAPABILITY = {
    INBODY_AGENT: INBODY_AGENT,
    NUTRITION_AGENT: LIFESTYLE_AGENT,
    TRAINING_AGENT: LIFESTYLE_AGENT,
    RAG_AGENT: KNOWLEDGE_AGENT,
    WEB_SEARCH_AGENT: KNOWLEDGE_AGENT,
    GENERAL_CHAT_AGENT: KNOWLEDGE_AGENT,
    "PersonalMemoryAgent": KNOWLEDGE_AGENT,
}


def public_specialists(capabilities):
    """Return ordered, unique public specialists for selected capabilities."""
    selected = []
    for capability in capabilities:
        specialist = SPECIALIST_BY_CAPABILITY.get(capability)
        if specialist and specialist not in selected:
            selected.append(specialist)
    return selected

AGENT_MAX_REQUEST_TIMEOUT_SECONDS = max(
    5.0,
    min(55.0, float(os.getenv("AGENT_MAX_REQUEST_TIMEOUT_SECONDS", "55"))),
)
AGENT_REQUEST_TIMEOUT_SECONDS = min(
    AGENT_MAX_REQUEST_TIMEOUT_SECONDS,
    max(1.0, float(os.getenv("AGENT_REQUEST_TIMEOUT_SECONDS", "50"))),
)
AGENT_COMPOSER_RESERVE_SECONDS = float(
    os.getenv("AGENT_COMPOSER_RESERVE_SECONDS", "15")
)
RAG_EMBEDDING_TIMEOUT_SECONDS = float(
    os.getenv("RAG_EMBEDDING_TIMEOUT_SECONDS", "15")
)
QDRANT_SEARCH_RESERVE_SECONDS = float(
    os.getenv("QDRANT_SEARCH_RESERVE_SECONDS", "5")
)
WEB_SEARCH_TIMEOUT_SECONDS = float(
    os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "10")
)
RERANK_TIMEOUT_SECONDS = float(
    os.getenv("RERANK_TIMEOUT_SECONDS", "5")
)
AGENT_MIN_CALL_TIMEOUT_SECONDS = max(
    0.05,
    float(os.getenv("AGENT_MIN_CALL_TIMEOUT_SECONDS", "0.25")),
)
AGENT_RETRY_BACKOFF_SECONDS = max(
    0.0,
    float(os.getenv("AGENT_RETRY_BACKOFF_SECONDS", "0.2")),
)
RAG_MAX_RETRIEVAL_QUERIES = max(
    1,
    int(os.getenv("RAG_MAX_RETRIEVAL_QUERIES", "1")),
)
RAG_COMPOSER_MAX_DOCS = max(
    1,
    int(os.getenv("RAG_COMPOSER_MAX_DOCS", "3")),
)
RAG_COMPOSER_MAX_CHARS_PER_DOC = max(
    200,
    int(os.getenv("RAG_COMPOSER_MAX_CHARS_PER_DOC", "700")),
)
AGENT_MAX_RETRIEVAL_CALLS = max(1, min(3, int(os.getenv("AGENT_MAX_RETRIEVAL_CALLS", "2"))))
AGENT_MAX_COMPOSER_CALLS = max(1, min(2, int(os.getenv("AGENT_MAX_COMPOSER_CALLS", "2"))))


def get_multi_agent_summary() -> Dict[str, Any]:
    return _public_summary(runtime_budget={
        "request_timeout_seconds": AGENT_REQUEST_TIMEOUT_SECONDS,
        "composer_reserve_seconds": AGENT_COMPOSER_RESERVE_SECONDS,
        "rag_max_retrieval_queries": RAG_MAX_RETRIEVAL_QUERIES,
        "max_retrieval_calls": AGENT_MAX_RETRIEVAL_CALLS,
        "max_composer_calls": AGENT_MAX_COMPOSER_CALLS,
        "rag_embedding_timeout_seconds": RAG_EMBEDDING_TIMEOUT_SECONDS,
        "rag_composer_max_docs": RAG_COMPOSER_MAX_DOCS,
        "rag_composer_max_chars_per_doc": RAG_COMPOSER_MAX_CHARS_PER_DOC,
    })
