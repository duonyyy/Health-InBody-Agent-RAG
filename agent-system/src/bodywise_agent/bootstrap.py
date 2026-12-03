"""Configure the Agent independently of Core source or its private environment."""
import os
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[2]


def configure_runtime() -> None:
    domain = os.getenv("AGENT_DOMAIN", os.getenv("DEFAULT_DOMAIN", "health_inbody")).strip()
    if domain != "health_inbody":
        raise RuntimeError("BodyWise requires AGENT_DOMAIN=health_inbody; no domain fallback is allowed")
    release = Path(os.getenv("HEALTH_AGENT_DATA_DIR", str(AGENT_ROOT / "data"))) / "health_knowledge_e5_v1"
    defaults = {
        "VECTOR_SIZE": "384",
        "CUSTOM_EMBEDDING_ENABLED": "true",
        "EMBEDDING_MODEL_ID": "intfloat/multilingual-e5-small",
        "EMBEDDING_MODEL_REVISION": "62ff60abe92eb88c1b297fabaad28f7ac77b5875",
        "EMBEDDING_QUERY_PREFIX": "query: ",
        "EMBEDDING_PASSAGE_PREFIX": "passage: ",
        "BM25_SNAPSHOT_PATH": str(release / "bm25_snapshot.json.gz"),
        "CORPUS_RELEASE_MANIFEST_PATH": str(release / "release.json"),
        "CACHE_NAMESPACE": "bodywise_health_agent",
        "USE_OPENAI_FALLBACK": "false",
    }
    for name, value in defaults.items():
        os.environ.setdefault(name, value)
