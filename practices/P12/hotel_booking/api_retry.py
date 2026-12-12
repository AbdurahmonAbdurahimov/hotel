"""P11 Step 6: retrying without making the problem worse.

Two rules, and a third that matters more than both:
  backoff   wait longer after each failure - 100 ms, 200, 400 ... up to a 3200 ms ceiling
  jitter    wait a RANDOM time between 0 and that ceiling
  deadline  stop when the next wait would pass the moment the caller stops waiting
"""
from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

BASE_MS = 100
CEILING_MS = 3200

T = TypeVar("T")


def with_backoff(
    operation: Callable[[], T],
    deadline_ms: int,
    wait: Callable[[int], int] | None = None,
    sleep: Callable[[int], None] | None = None,
    now: Callable[[], float] | None = None,
) -> T:
    """Runs operation until it returns without raising, or until the deadline."""
    wait = wait or (lambda ceiling: random.randint(0, ceiling))
    sleep = sleep or (lambda ms: time.sleep(ms / 1000))
    now = now or (lambda: time.monotonic() * 1000)

    start = now()
    ceiling = BASE_MS
    while True:
        try:
            return operation()
        except Exception:
            pause = wait(ceiling)
            if now() - start + pause > deadline_ms:
                raise
            sleep(pause)
            ceiling = min(ceiling * 2, CEILING_MS)
