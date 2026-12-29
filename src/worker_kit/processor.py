from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol

from pydantic import ValidationError

from .schemas import JobRecord, JobRequest, JobStatus, StructuredInsight
from .store import JobStore


class ModelProvider(Protocol):
    """Protocol for any LLM or structured extraction backend."""

    def generate_structured(self, request: JobRequest) -> dict[str, Any]: ...


class DeterministicFallbackProvider:
    """Safe rule-based fallback used when primary model output fails validation."""

    def generate_structured(self, request: JobRequest) -> dict[str, Any]:
        snippet = request.payload.strip().splitlines()[0][:120]
        return {
            "summary": f"Deterministic summary for {request.topic}: {snippet}",
            "risk_level": "MEDIUM",
            "action_items": [
                f"Review input payload for '{request.topic}'",
                "Verify downstream contract before automated execution",
            ],
        }


class ResilientJobProcessor:
    """Executes jobs with strict Pydantic validation and deterministic fallback."""

    def __init__(
        self,
        store: JobStore,
        primary_provider: ModelProvider,
        fallback_provider: ModelProvider | None = None,
    ) -> None:
        self._store = store
        self._primary = primary_provider
        self._fallback = fallback_provider or DeterministicFallbackProvider()

    def process(self, job_id: str) -> JobRecord:
        record = self._store.get(job_id)
        if record is None:
            raise KeyError(f"Job not found: {job_id}")

        record.status = JobStatus.RUNNING
        record.updated_at = datetime.now(timezone.utc)
        self._store.save(record)

        last_error: str | None = None
        for _attempt in range(2):
            try:
                raw = self._primary.generate_structured(record.request)
                validated = StructuredInsight.model_validate(raw)
                record.result = validated
                record.status = JobStatus.COMPLETED
                record.used_fallback = False
                record.error_detail = None
                record.updated_at = datetime.now(timezone.utc)
                self._store.save(record)
                return record
            except (ValidationError, RuntimeError, ValueError, TimeoutError, OSError) as exc:
                last_error = str(exc)

        fallback_raw = self._fallback.generate_structured(record.request)
        record.result = StructuredInsight.model_validate(fallback_raw)
        record.status = JobStatus.FALLBACK_COMPLETED
        record.used_fallback = True
        record.error_detail = last_error
        record.updated_at = datetime.now(timezone.utc)
        self._store.save(record)
        return record
