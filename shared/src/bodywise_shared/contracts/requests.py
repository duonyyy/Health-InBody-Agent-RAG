"""AI request wire schemas; no runtime or database dependencies."""
import os
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
DEFAULT_VECTOR_SIZE = int(os.getenv("VECTOR_SIZE", "384"))

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)
    use_rerank: bool = True


class CollectionCreateRequest(BaseModel):
    collection_name: str = Field(min_length=3, max_length=255)
    vector_size: int = Field(default=DEFAULT_VECTOR_SIZE, ge=1)


class DocumentCreateRequest(BaseModel):
    id: str = Field(min_length=1, max_length=256)
    question: Optional[str] = Field(default="", max_length=2000)
    content: str = Field(min_length=1, max_length=100000)
    collection_name: str = Field(min_length=3, max_length=255)
    corpus_version: Optional[str] = Field(default=None, max_length=128)
    metadata: Optional[Dict[str, Any]] = None


class DocumentsIndexRequest(BaseModel):
    documents: List[Dict[str, Any]] = Field(min_length=1, max_length=100)
    collection_name: str = Field(min_length=3, max_length=255)
    corpus_version: Optional[str] = Field(default=None, max_length=128)


class SummaryRequest(BaseModel):
    text: str = Field(min_length=1, max_length=50000)
    report_mode: bool = False


class BmiRequest(BaseModel):
    weight_kg: float = Field(gt=0, le=500)
    height_cm: float = Field(ge=30, le=300)


class PbfRequest(BaseModel):
    pbf_percent: float = Field(ge=0, le=100)
    sex: Optional[str] = None


class VisceralFatRequest(BaseModel):
    visceral_fat_level: float = Field(ge=0, le=100)


class NutritionRequest(BaseModel):
    goal: str = "fat_loss"
    weight_kg: float = Field(gt=0, le=500)
    activity_level: str = "moderate"


class TrainingRequest(BaseModel):
    goal: str = "fat_loss"
    fitness_level: str = "beginner"
    days_per_week: int = Field(default=3, ge=1, le=7)


class SafetyRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    conditions: Optional[List[str]] = None
