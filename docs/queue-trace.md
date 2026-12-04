# Notification queue trace

## Before the queue (Step 1)
With `HOTEL_EMAIL_SECONDS=1`, `POST /reservations` took ~1.02 s per booking because `EmailNotificationSender.send_confirmation` blocked the HTTP request thread.

## Why an unbounded queue is not the answer (Step 3)
With `HOTEL_QUEUE_CAPACITY=10000`, a burst of 30 bookings finished in 0.1 s, leaving 29 jobs queued in memory. Under 30,000 bookings, memory would grow without bound until OOM.

## Bounded queue with back-pressure (Step 4)
With `capacity=10` and `workers=1`, `QueuedNotificationSender` accepts up to 10 queued confirmations and refuses excess confirmations immediately (`notificationsRejected`), keeping `POST /reservations` fast while bounding memory.

## Graceful shutdown (Step 6)
`notifications.close(drain=True)` calls `queue.join()` so all accepted confirmations are delivered before the worker stops.
