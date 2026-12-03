"""Validate the internal OCR wire contract without importing the OCR engine."""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LIMITS = {'height_cm': (50, 250), 'weight_kg': (20, 400), 'smm_kg': (0, 200),
          'bfm_kg': (0, 250), 'pbf_percent': (0, 80), 'visceral_fat_level': (0, 50),
          'body_water_l': (0, 200)}
Metric = Literal['height_cm', 'weight_kg', 'smm_kg', 'bfm_kg', 'pbf_percent',
                 'visceral_fat_level', 'body_water_l']


class OcrEvidence(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    line_ids: list[str] = Field(min_length=1, max_length=12)
    bbox: list[float] = Field(min_length=4, max_length=4)
    text: str = Field(min_length=1, max_length=160)
    recognition_score: float = Field(ge=0, le=1)

    @field_validator('bbox')
    @classmethod
    def valid_box(cls, box):
        if not all(0 <= n <= 1 for n in box) or box[0] >= box[2] or box[1] >= box[3]:
            raise ValueError('Invalid bbox')
        return box


class OcrField(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    value: float
    raw_text: str = Field(min_length=1, max_length=80)
    page_number: int = Field(ge=1, le=10)
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: OcrEvidence | None = None

    @field_validator('value', mode='before')
    @classmethod
    def number_only(cls, value):
        if isinstance(value, bool) or not isinstance(value, (float, int)):
            raise ValueError('Expected numeric value')
        return value


class OcrResult(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    document_type: Literal['inbody_result']
    parser_version: Literal['inbody-v1', 'inbody-paddle-v1', 'inbody-paddle-v2']
    status: Literal['needs_confirmation']
    extracted_fields: dict[Metric, OcrField]
    unresolved_fields: list[Metric] = Field(max_length=7)
    warnings: list[str] = Field(max_length=100)

    @model_validator(mode='after')
    def consistent_fields(self):
        if len(set(self.unresolved_fields)) != len(self.unresolved_fields):
            raise ValueError('Duplicate unresolved fields')
        if set(self.extracted_fields) & set(self.unresolved_fields):
            raise ValueError('Contradictory OCR fields')
        for name, item in self.extracted_fields.items():
            if not LIMITS[name][0] <= item.value <= LIMITS[name][1]:
                raise ValueError('Field outside measurement limits')
            numbers = re.findall(r'[-+]?\d+(?:[.,]\d+)?', item.raw_text)
            if len(numbers) != 1 or abs(float(numbers[0].replace(',', '.')) - item.value) > .000001:
                raise ValueError('Raw text does not match value')
            if self.parser_version == 'inbody-paddle-v2':
                ev = item.evidence
                if ev is None or not all(re.fullmatch(fr'p{item.page_number}-l[1-9]\d*', i) for i in ev.line_ids):
                    raise ValueError('Missing or mismatched evidence')
                if item.raw_text not in ev.text:
                    raise ValueError('Raw text absent from evidence')
        if self.parser_version == 'inbody-paddle-v2' and set(self.extracted_fields) | set(self.unresolved_fields) != set(LIMITS):
            raise ValueError('Incomplete field partition')
        return self
