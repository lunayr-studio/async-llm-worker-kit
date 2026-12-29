from __future__ import annotations

import os
import signal
import sys

from redis import Redis

from .processor import DeterministicFallbackProvider, ResilientJobProcessor
from .store import RedisJobStore


def main() -> int:
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    store = RedisJobStore(Redis.from_url(redis_url))
    processor = ResilientJobProcessor(store=store, primary_provider=DeterministicFallbackProvider())

    running = True

    def stop(_signum: int, _frame: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    while running:
        job_id = store.dequeue(timeout_s=2)
        if job_id:
            processor.process(job_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
