from __future__ import annotations

import os
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, status
from redis import Redis

from .schemas import JobRecord, JobRequest
from .store import InMemoryJobStore, JobStore, RedisJobStore


def build_default_store() -> JobStore:
    redis_url = os.getenv("REDIS_URL", "").strip()
    if redis_url:
        return RedisJobStore(Redis.from_url(redis_url))
    return InMemoryJobStore()


def create_app(store: JobStore | None = None) -> FastAPI:
    active_store = store or build_default_store()
    app = FastAPI(title="Async LLM Worker Kit", version="1.0.0")

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "UP"}

    @app.post("/api/v1/jobs", response_model=JobRecord, status_code=status.HTTP_202_ACCEPTED)
    def submit_job(
        payload: JobRequest,
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> JobRecord:
        if idempotency_key:
            existing = active_store.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                return existing

        record = JobRecord(idempotency_key=idempotency_key, request=payload)
        active_store.save(record)
        active_store.enqueue(record.job_id)
        return record

    @app.get("/api/v1/jobs/{job_id}", response_model=JobRecord)
    def get_job(job_id: str) -> JobRecord:
        record = active_store.get(job_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        return record

    return app


app = create_app()
