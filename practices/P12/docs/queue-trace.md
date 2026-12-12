# Notification queue trace

## Before the queue (Step 1)
With `HOTEL_EMAIL_SECONDS=1`, `POST /reservations` took ~1.02 s per booking (30 bookings took ~30.3 s) because `EmailNotificationSender.send_confirmation` ran synchronously inside the HTTP request thread after the reservation was already committed.

## Why an unbounded queue is not the answer (Step 3)
With `HOTEL_QUEUE_CAPACITY=10000`, a burst of 30 bookings finished in ~0.1 s (`Accepted: 30`, `Rejected: 0`), leaving 29 jobs queued in memory (`notificationsQueued: 29`). Under a burst of 30,000 bookings, memory would grow without bound until the process crashed with OOM and took bookings down with it.

## Bounded queue with backpressure (Steps 4–5)
With `capacity=10` and `workers=1`, `QueuedNotificationSender` uses non-blocking `put_nowait` to accept up to 10 queued confirmations and immediately refuses and counts excess confirmations (`notificationsRejected`), while all 30 bookings still succeed in milliseconds. `GET /stats` exposes `notificationsAccepted`, `notificationsRejected`, `notificationsCompleted`, and `notificationsQueued`, preserving `accepted == completed + queued + in_flight`.

## What stopping the app does (Step 6)
On clean shutdown (`Ctrl+C`), `main.py` calls `notifications.close(drain=True)`, which waits on `queue.join()` until every accepted confirmation is sent (`accepted == completed`, `queued == 0`) before stopping the worker thread. Without draining (`close(drain=False)`), queued items remain uncompleted when the process exits.

## What this design still loses
Because the queue lives in process memory rather than PostgreSQL, an abrupt crash (`kill -9`, container OOM, or power loss) loses every confirmation currently in the queue or in flight while the committed reservations remain in PostgreSQL — with no log or counter recording which guests were owed an email. The durable fix is the **transactional outbox** (writing the notification job in the same database transaction as the reservation, planned for P17).
