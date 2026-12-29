from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FALLBACK_COMPLETED = "FALLBACK_COMPLETED"
    FAILED = "FAILED"


class JobRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    payload: str = Field(min_length=1, max_length=4000)


class StructuredInsight(BaseModel):
    summary: str = Field(min_length=5, max_length=500)
    risk_level: str = Field(pattern="^(LOW|MEDIUM|HIGH)$")
    action_items: list[str] = Field(min_length=1, max_length=5)


class JobRecord(BaseModel):
    job_id: str = Field(default_factory=lambda: str(uuid4()))
    idempotency_key: Optional[str] = None
    request: JobRequest
    status: JobStatus = JobStatus.QUEUED
    result: Optional[StructuredInsight] = None
    used_fallback: bool = False
    error_detail: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
