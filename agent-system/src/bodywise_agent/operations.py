"""Internal AI operations; public authorization and user storage stay in Core."""
from fastapi import APIRouter, HTTPException
from bodywise_shared.contracts.requests import (
    SearchRequest, SummaryRequest, BmiRequest, PbfRequest, VisceralFatRequest,
    NutritionRequest, TrainingRequest,
)
from bodywise_shared.runtime.execution import get_lane, CapacityExceededError, QueueTimeoutError
from bodywise_shared.runtime.budget import BudgetExhaustedError, RequestBudget
from bodywise_agent.health.tools import (calculate_bmi, evaluate_body_fat_percentage, evaluate_visceral_fat,
                          suggest_nutrition_goal, suggest_training_plan)
from bodywise_agent.llm.summarizer import summarize_health_report, summarize_text
from bodywise_agent.rag.search import hybrid_search
from bodywise_agent.rag.corpus_lifecycle import CorpusReleaseMismatchError
from bodywise_agent.rag.retrieval_errors import RetrievalDependencyError
from .http_support import current_timeout

router = APIRouter(prefix="/internal/v1")


async def run(lane, fn, *args, **kwargs):
    budget = RequestBudget.start(current_timeout.get(), max_timeout_seconds=55)
    try:
        return await get_lane(lane).run(fn, *args, **kwargs,
            timeout=budget.remaining_seconds(), deadline_monotonic=budget.deadline_monotonic,
            raise_on_timeout=True, budget=budget, pass_cancel_event=False)
    except (CapacityExceededError, QueueTimeoutError):
        raise HTTPException(503, "Dịch vụ đang bận.")
    except BudgetExhaustedError:
        raise HTTPException(504, "Hết thời gian xử lý.")
    except (CorpusReleaseMismatchError, RetrievalDependencyError):
        raise HTTPException(503, "Dịch vụ tìm kiếm chưa sẵn sàng.")
    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Agent operation failed (%s)", type(exc).__name__)
        raise HTTPException(503, "Dịch vụ xử lý tạm thời không khả dụng.") from exc


@router.post("/search")
async def search(data: SearchRequest):
    results = await run("search", hybrid_search, data.query, limit=data.limit, use_rerank=data.use_rerank)
    return {"query": data.query, "results": results}


@router.post("/summarize")
async def summarize(data: SummaryRequest):
    fn = summarize_health_report if data.report_mode else summarize_text
    return {"summary": await run("summarize", fn, data.text)}


def tool_result(result):
    if result.get("error"):
        raise HTTPException(422, "Thông số sức khỏe không hợp lệ.")
    return result


@router.post("/tools/bmi")
async def bmi(data: BmiRequest):
    return tool_result(calculate_bmi(data.weight_kg, data.height_cm))


@router.post("/tools/pbf")
async def pbf(data: PbfRequest):
    return tool_result(evaluate_body_fat_percentage(data.pbf_percent, data.sex))


@router.post("/tools/visceral-fat")
async def visceral_fat(data: VisceralFatRequest):
    return tool_result(evaluate_visceral_fat(data.visceral_fat_level))


@router.post("/tools/nutrition")
async def nutrition(data: NutritionRequest):
    return tool_result(suggest_nutrition_goal(data.goal, data.weight_kg, data.activity_level))


@router.post("/tools/training")
async def training(data: TrainingRequest):
    return tool_result(suggest_training_plan(data.goal, data.fitness_level, data.days_per_week))
