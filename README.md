# async-llm-worker-kit

Production-oriented Python starter for **asynchronous AI/LLM pipelines** with **Redis queues**, **idempotency keys**, **strict Pydantic v2 output validation**, and **deterministic fallback workers**.

---

## Async Execution Lifecycle

```mermaid
flowchart LR
    Client([Client]) --> API[FastAPI / api.py]
    API --> Store[(Job Store<br/>store.py)]
    Worker[Background Worker<br/>worker.py] --> Store
    Worker --> Proc[LLM Processor<br/>processor.py]
    Proc --> Store
    Client -. Poll Job Status .-> API
```

## Reliability Features

- **Idempotent Ingestion:** `Idempotency-Key` header deduplicates client retries via `RedisJobStore` / `InMemoryJobStore` before queuing.
- **Bounded Retry + Deterministic Fallback:** `ResilientJobProcessor` retries primary model generation once on `ValidationError` or runtime provider errors, then routes to `DeterministicFallbackProvider` (`FALLBACK_COMPLETED`) so jobs never stall or leave corrupt state.
- **Strict Pydantic v2 Contracts:** Every output is validated against `StructuredInsight` (`summary`, `risk_level` enum, bounded `action_items`) before persistence.
- **Graceful Shutdown &amp; TTL State:** `worker.py` handles `SIGINT`/`SIGTERM` cleanly, and Redis records expire automatically (`JOB_TTL_SECONDS`).

## Quickstart (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- API &amp; Swagger UI: `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/api/v1/health`

### Sample Request &amp; Polling Response

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: req-001" \
  -d '{"topic": "API Contract Governance", "payload": "Service A and B share OpenAPI 3 specs."}'
```

`202 Accepted`:

```json
{
  "job_id": "8c5f2c4e-9c1b-4c5c-9c42-2f51290b2e1a",
  "idempotency_key": "req-001",
  "status": "QUEUED",
  "used_fallback": false
}
```

Polling `GET /api/v1/jobs/8c5f2c4e-9c1b-4c5c-9c42-2f51290b2e1a` returns `200 OK`:

```json
{
  "job_id": "8c5f2c4e-9c1b-4c5c-9c42-2f51290b2e1a",
  "status": "COMPLETED",
  "used_fallback": false,
  "result": {
    "summary": "Validated insight for API Contract Governance",
    "risk_level": "LOW",
    "action_items": ["Ship schema contract"]
  }
}
```

## Local Development &amp; Verification

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
mypy src tests
pytest -v
```

## License

MIT - [LUNAYR Studio](https://lunayr.fr)

## Lunayr Studio Reference Stack

Part of the open-source engineering portfolio maintained by [Lunayr Studio](https://lunayr.fr):

| Repository | Stack | Focus |
| :--- | :--- | :--- |
| [`spring-nextjs-lockstep`](https://github.com/lunayr-studio/spring-nextjs-lockstep) | Java 21 · Spring Boot · Next.js · OpenAPI | Type-safe full-stack contract sync & drift prevention |
| [`angular-spring-enterprise-starter`](https://github.com/lunayr-studio/angular-spring-enterprise-starter) | Java 21 · Spring Boot 3.4 · Angular | Enterprise patterns: RFC 7807 `ProblemDetail`, MDC correlation IDs, HTTP interceptors |
| [`playwright-release-gate`](https://github.com/lunayr-studio/playwright-release-gate) | TypeScript · Playwright · GitHub Actions | Reusable CI release gate for `a11y`, `layout`, `links`, and `seo` |
| [`async-llm-worker-kit`](https://github.com/lunayr-studio/async-llm-worker-kit) | Python · Async Worker · Docker | Queue-backed asynchronous LLM job processing with decoupled API & worker |
