"""Deterministic health calculation endpoints."""

from fastapi import APIRouter

from bodywise_shared.safety.medical import check_medical_safety
from bodywise_shared.runtime.budget import RequestBudget, BudgetExhaustedError
from bodywise_shared.runtime.execution import get_lane, CapacityExceededError, QueueTimeoutError
from bodywise_core.api.common import _raise_lane_http_error
from bodywise_core.services.runtime_gateway import call_runtime
from bodywise_core.api.schemas import (
    BmiRequest,
    NutritionRequest,
    PbfRequest,
    SafetyRequest,
    TrainingRequest,
    VisceralFatRequest,
)

router = APIRouter(prefix="/tools", tags=["tools"])


async def _tool(name, data):
    budget = RequestBudget.start(5.0, max_timeout_seconds=5.0)
    try:
        return await get_lane("search").run(
            call_runtime, "tools/" + name, data.model_dump(),
            deadline_monotonic=budget.deadline_monotonic, budget=budget, pass_cancel_event=False)
    except (CapacityExceededError, QueueTimeoutError, BudgetExhaustedError) as exc:
        _raise_lane_http_error(exc)


@router.post("/bmi")
async def bmi_endpoint(data: BmiRequest):
    return await _tool("bmi", data)


@router.post("/pbf")
async def pbf_endpoint(data: PbfRequest):
    return await _tool("pbf", data)


@router.post("/visceral-fat")
async def visceral_fat_endpoint(data: VisceralFatRequest):
    return await _tool("visceral-fat", data)


@router.post("/nutrition")
async def nutrition_endpoint(data: NutritionRequest):
    return await _tool("nutrition", data)


@router.post("/training")
async def training_endpoint(data: TrainingRequest):
    return await _tool("training", data)


@router.post("/safety")
async def safety_endpoint(data: SafetyRequest):
    return check_medical_safety(data.question, data.conditions)
