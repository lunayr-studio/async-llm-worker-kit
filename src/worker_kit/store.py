from __future__ import annotations

from typing import Protocol, cast

from redis import Redis

from .schemas import JobRecord


class JobStore(Protocol):
    """Persistence and queue interface for asynchronous jobs."""

    def save(self, record: JobRecord) -> None: ...
    def get(self, job_id: str) -> JobRecord | None: ...
    def get_by_idempotency_key(self, key: str) -> JobRecord | None: ...
    def enqueue(self, job_id: str) -> None: ...
    def dequeue(self, timeout_s: int = 2) -> str | None: ...


class InMemoryJobStore:
    """Zero-dependency store for tests and local development."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._idem: dict[str, str] = {}
        self._queue: list[str] = []

    def save(self, record: JobRecord) -> None:
        self._jobs[record.job_id] = record
        if record.idempotency_key:
            self._idem[record.idempotency_key] = record.job_id

    def get(self, job_id: str) -> JobRecord | None:
        return self._jobs.get(job_id)

    def get_by_idempotency_key(self, key: str) -> JobRecord | None:
        job_id = self._idem.get(key)
        return self._jobs.get(job_id) if job_id else None

    def enqueue(self, job_id: str) -> None:
        self._queue.append(job_id)

    def dequeue(self, timeout_s: int = 2) -> str | None:
        return self._queue.pop(0) if self._queue else None


class RedisJobStore:
    """Redis-backed job store and FIFO queue for multi-worker deployments."""

    QUEUE_KEY = "worker_kit:queue"

    def __init__(self, client: Redis, ttl_seconds: int = 86400) -> None:
        self._client = client
        self._ttl = ttl_seconds

    def save(self, record: JobRecord) -> None:
        self._client.setex(f"worker_kit:job:{record.job_id}", self._ttl, record.model_dump_json())
        if record.idempotency_key:
            self._client.setex(f"worker_kit:idem:{record.idempotency_key}", self._ttl, record.job_id)

    def get(self, job_id: str) -> JobRecord | None:
        raw = cast("str | bytes | None", self._client.get(f"worker_kit:job:{job_id}"))
        if not raw:
            return None
        return JobRecord.model_validate_json(raw)

    def get_by_idempotency_key(self, key: str) -> JobRecord | None:
        job_id = self._client.get(f"worker_kit:idem:{key}")
        if not job_id:
            return None
        job_id_str = job_id.decode("utf-8") if isinstance(job_id, bytes) else str(job_id)
        return self.get(job_id_str)

    def enqueue(self, job_id: str) -> None:
        self._client.rpush(self.QUEUE_KEY, job_id)

    def dequeue(self, timeout_s: int = 2) -> str | None:
        item = cast("tuple[bytes, bytes] | None", self._client.blpop([self.QUEUE_KEY], timeout=timeout_s))
        if not item:
            return None
        _, raw_id = item
        return raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
