"""Extraction contract. OCR values remain unconfirmed until a user reviews them."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    line_ids: list[str] = Field(min_length=1, max_length=12)
    bbox: list[float] = Field(min_length=4, max_length=4)
    text: str = Field(min_length=1, max_length=160)
    recognition_score: float = Field(ge=0, le=1)

    @field_validator('bbox')
    @classmethod
    def valid_box(cls, box):
        if not all(0 <= n <= 1 for n in box) or box[0] >= box[2] or box[1] >= box[3]:
            raise ValueError('Invalid normalized evidence bbox')
        return box


class ExtractedField(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    value: float
    raw_text: str = Field(min_length=1, max_length=80)
    page_number: int = Field(ge=1)
    # Calibrated confidence from OCR or None if not calibrated
    confidence: Optional[float] = Field(default=None, ge=0, le=1)
    evidence: Evidence


class InBodyResponse(BaseModel):
    document_type: Literal["inbody_result"] = "inbody_result"
    parser_version: Literal["inbody-paddle-v2", "inbody-paddle-v1", "inbody-v1"] = "inbody-paddle-v2"
    status: Literal["needs_confirmation"] = "needs_confirmation"
    extracted_fields: dict[str, ExtractedField] = Field(default_factory=dict)
    unresolved_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
