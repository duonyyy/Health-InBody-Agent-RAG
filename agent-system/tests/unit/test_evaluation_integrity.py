"""Evaluation must not fabricate evidence quality from structural metadata."""
import importlib.util
from pathlib import Path

import pytest


@pytest.mark.parametrize("citations,claims", [([], []), ([{"id": 1, "title": "X"}], [{"supported": True}])])
def test_no_independent_review_means_no_precision_score(monkeypatch, citations, claims):
    source = Path(__file__).resolve().parents[2] / "evals" / "run_benchmark.py"
    spec = importlib.util.spec_from_file_location("health_benchmark", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "get_auth_token", lambda: "synthetic")
    class Response:
        status_code = 200
        def json(self):
            return {"status": "ok", "answer": "synthetic", "citations": citations,
                    "claim_evidence_links": claims}
    monkeypatch.setattr(module.requests, "post", lambda *args, **kwargs: Response())
    result = module.evaluate_end_to_end([{"id": "inbody_001", "query": "BMI là gì?", "category": "inbody"}])
    assert result["citation_precision"] is None
    assert result["claim_support_rate"] is None
    assert result["evidence_metrics_status"] == "not_evaluated_independently"


def test_type_match_is_not_recall_or_relevance(monkeypatch):
    source = Path(__file__).resolve().parents[2] / "evals" / "run_benchmark.py"
    spec = importlib.util.spec_from_file_location("health_benchmark_retrieval", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "hybrid_search", lambda *a, **kw: [{"content_type": "medical_safety", "title": "Unrelated"}])
    result = module.evaluate_retrieval([{"id": "one", "query": "diabetes", "target_content_types": ["medical_safety"], "keywords": ["diabetes"]}])
    assert result["top1_type_proxy"] == 100
    assert result["recall_at_5"] is None and result["strict_top_1"] is None and result["mrr"] is None
    assert result["relevance_metrics_status"] == "not_evaluated_no_document_labels"
