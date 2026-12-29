from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from worker_kit.api import create_app
from worker_kit.processor import ResilientJobProcessor
from worker_kit.schemas import JobRequest, JobStatus
from worker_kit.store import InMemoryJobStore


class ValidProvider:
    def generate_structured(self, request: JobRequest) -> dict[str, Any]:
        return {
            "summary": f"Validated insight for {request.topic}",
            "risk_level": "LOW",
            "action_items": ["Ship schema contract"],
        }


class BrokenProvider:
    def generate_structured(self, request: JobRequest) -> dict[str, Any]:
        return {"summary": "bad", "risk_level": "INVALID_ENUM", "action_items": []}


def test_idempotent_submission_and_processing() -> None:
    store = InMemoryJobStore()
    client = TestClient(create_app(store=store))

    body = {"topic": "Schema Drift", "payload": "Keep OpenAPI and TS types aligned."}
    first = client.post("/api/v1/jobs", json=body, headers={"Idempotency-Key": "k-123"})
    second = client.post("/api/v1/jobs", json=body, headers={"Idempotency-Key": "k-123"})

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]

    job_id = store.dequeue()
    assert job_id is not None
    assert job_id == first.json()["job_id"]

    processor = ResilientJobProcessor(store=store, primary_provider=ValidProvider())
    done = processor.process(job_id)
    assert done.status == JobStatus.COMPLETED
    assert done.used_fallback is False

    fetched = client.get(f"/api/v1/jobs/{job_id}")
    assert fetched.status_code == 200
    assert fetched.json()["result"]["risk_level"] == "LOW"


def test_invalid_model_output_triggers_deterministic_fallback() -> None:
    store = InMemoryJobStore()
    client = TestClient(create_app(store=store))

    res = client.post("/api/v1/jobs", json={"topic": "LLM Hallucination", "payload": "Corrupt JSON payload"})
    job_id = res.json()["job_id"]

    processor = ResilientJobProcessor(store=store, primary_provider=BrokenProvider())
    done = processor.process(job_id)

    assert done.status == JobStatus.FALLBACK_COMPLETED
    assert done.used_fallback is True
    assert done.result is not None
    assert done.result.risk_level == "MEDIUM"
    assert done.error_detail is not None
