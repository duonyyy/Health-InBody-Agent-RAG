"""Bounded JSON memory snapshots and untrusted Agent proposals."""
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class MemoryCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["response_preference", "dietary_preference", "exercise_preference"]
    text: str = Field(min_length=3, max_length=240)


class MemorySnapshot(BaseModel):
    """Core has already enforced owner, consent, confirmation and retention."""
    model_config = ConfigDict(extra="forbid")

    available: bool = False
    reason: Optional[str] = Field(default=None, max_length=256)
    confirmed_memory: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    memory_events: list[dict[str, Any]] = Field(default_factory=list, max_length=6)
    profile: Optional[dict[str, Any]] = None
    active_goal: Optional[dict[str, Any]] = None
    latest_confirmed_measurement: Optional[dict[str, Any]] = None
    provenance: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
