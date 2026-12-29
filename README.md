# async-llm-worker-kit

Production-oriented Python 3.12 starter for **asynchronous AI/LLM pipelines** with **Redis queues**, **idempotency keys**, **strict Pydantic v2 output validation**, and **deterministic fallback workers**.

---

## Why This Pattern

Bolting an LLM call directly onto a synchronous HTTP handler causes request timeouts, duplicate billable runs on client retries, and silent schema drift when a model returns malformed JSON.

`async-llm-worker-kit` decouples ingestion from execution:

```text
POST /api/v1/jobs (Idempotency-Key)
   │
   ▼
[ FastAPI ] ──(dedup & enqueue)──▶ [ Redis Queue ] ──▶ [ Async Worker ]
                                                             │
                                                Pydantic v2 Validation
                                                   ├── valid ──▶ COMPLETED
                                                   └── invalid ─▶ Deterministic Fallback
```

## Features

- **Idempotent Job Submission:** `Idempotency-Key` prevents duplicate queue entries on network retries.
- **Strict Pydantic v2 Contracts:** Every model payload is validated against `StructuredInsight` before state transition.
- **Deterministic Fallback Policy:** If a model provider raises an error or fails schema validation after retry, a deterministic fallback produces a safe, auditable result (`FALLBACK_COMPLETED`) instead of crashing the pipeline.
- **Clean Store Abstraction:** `InMemoryJobStore` for zero-dependency unit tests and `RedisJobStore` for multi-worker production deployments.

## Quickstart (Docker Compose)

```bash
docker compose up --build
```

- API &amp; Swagger UI: `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/api/v1/health`

### Submit a Job

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: req-001" \
  -d '{"topic": "API Contract Governance", "payload": "Service A and B share OpenAPI 3 specs."}'
```

## Local Development &amp; Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Project Structure

```text
src/worker_kit/
  api.py        # FastAPI endpoints (/api/v1/jobs, /api/v1/health)
  processor.py  # ModelProvider protocol, Pydantic validation, deterministic fallback
  schemas.py    # Strict Pydantic v2 contracts and job status enum
  store.py      # JobStore protocol (InMemoryJobStore + RedisJobStore)
  worker.py     # Async Redis queue consumer loop
tests/
  test_processor_and_api.py
```

## License

MIT - [LUNAYR Studio](https://lunayr.fr)
