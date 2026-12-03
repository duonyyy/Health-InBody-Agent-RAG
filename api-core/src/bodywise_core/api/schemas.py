"""Public API schemas for Health/InBody Agent RAG backend."""

from datetime import date
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from bodywise_shared.contracts.requests import DEFAULT_VECTOR_SIZE


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=1500)


class CompleteRequest(BaseModel):
    bot_id: str = Field(default="health-inbody-agent", max_length=128)
    user_id: Optional[str] = Field(default=None, min_length=1)
    user_message: str = Field(min_length=1, max_length=4000)
    # Deprecated compatibility input; never used as server history.
    history: Optional[List[HistoryTurn]] = Field(default=None, max_length=10)
    conversation_id: Optional[UUID] = None
    sync_request: Optional[bool] = True


class AgentRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: Optional[List[HistoryTurn]] = Field(default=None, max_length=10)
    user_id: Optional[str] = None
    conversation_id: Optional[UUID] = None


from bodywise_shared.contracts.requests import SearchRequest, CollectionCreateRequest, DocumentCreateRequest, DocumentsIndexRequest, SummaryRequest, BmiRequest, PbfRequest, VisceralFatRequest, NutritionRequest, TrainingRequest, SafetyRequest


class UserProfileRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    sex: Optional[str] = None
    birth_year: Optional[int] = None
    height_cm: Optional[float] = None
    activity_level: Optional[str] = None
    goal: Optional[str] = None
    medical_conditions: Optional[str] = None


class InBodyMeasurementRequest(BaseModel):
    measurement_date: date
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    bmi: Optional[float] = None
    smm_kg: Optional[float] = None
    bfm_kg: Optional[float] = None
    pbf_percent: Optional[float] = None
    visceral_fat_level: Optional[float] = None
    body_water_l: Optional[float] = None
    recommendation_goal: Optional[str] = None
    source_file: Optional[str] = None
    raw_payload: Optional[Dict[str, Any]] = None


__all__ = [
    "HistoryTurn",
    "AgentRequest",
    "BmiRequest",
    "CollectionCreateRequest",
    "CompleteRequest",
    "DocumentCreateRequest",
    "DocumentsIndexRequest",
    "InBodyMeasurementRequest",
    "NutritionRequest",
    "PbfRequest",
    "SafetyRequest",
    "SearchRequest",
    "SummaryRequest",
    "TrainingRequest",
    "UserProfileRequest",
    "VisceralFatRequest",
]
