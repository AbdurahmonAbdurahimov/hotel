# ADR-004: Send confirmation emails from a bounded queue

- Status: accepted
- Date: 2026-11-14
- Supersedes: nothing. Extends ADR-003 (the booking rule in the database).

## Context

Sending the confirmation email inside the booking request made a 4 ms booking take a full second
(`docs/queue-trace.md`). The guest waits for a mail server for no reason: the room is already
theirs the moment the reservation is committed.

Moving email sending off the request path requires somewhere to hold pending jobs. An unbounded
in-memory queue trades slow requests for an unbounded memory leak: a burst of 30 bookings left 29
jobs in memory, and a burst of 30,000 would grow until the process ran out of memory and crashed.

## Decision

Send confirmations from a **bounded in-memory queue** drained by a background worker
(`QueuedNotificationSender`):

- The queue holds 10 jobs (`capacity=10`) and runs 1 background worker (`workers=1`).
- When the queue is full, `send_confirmation` refuses the job immediately (`put_nowait`) and
  increments `rejected` rather than blocking the booking request. The booking still succeeds.
- Four counters are published on `GET /stats`: `notificationsAccepted`, `notificationsRejected`,
  `notificationsCompleted`, and `notificationsQueued`, satisfying
  `accepted = completed + queued + in_flight`.
- Clean shutdown drains the queue (`close(drain=True)`) before stopping the worker.

## Alternatives considered

- **No queue (synchronous in request):** Every guest waits a full second for the mail server, and a
  mail server outage slows or breaks booking responses.
- **An unbounded queue:** Has no limit other than machine RAM; sustained bursts grow memory until
  the whole app crashes.
- **An actor per room:** One mailbox per room would also serialize bookings and move the booking
  rule out of PostgreSQL, contradicting ADR-003, with far more machinery than one email stage needs.
- **A reactive pipeline:** Built-in backpressure composes well across multiple stages, but we only
  have a single fire-and-forget stage.
- **Fork–join:** Splits one piece of work into parts and waits for all of them; sending an email is
  not part of deciding the booking and nobody waits for it.
- **Structured concurrency:** Guarantees child tasks cannot outlive their parent request scope,
  which is the exact opposite of letting the email finish after the request returns.
- **Software transactional memory (STM):** Composes shared in-memory state mutations without locks;
  here there is no shared domain state to compose beyond a thread-safe queue.

## Consequences

- Bookings answer in milliseconds and no longer depend on mail server latency.
- **Under a burst, some guests get a confirmed room and no confirmation email** — counted visibly
  in `notificationsRejected` rather than hidden as latency or OOM crashes.
- **The queue is in memory: a clean shutdown drains it, but `kill -9` or a process crash loses
  every queued confirmation with nothing recording what was lost**, while the reservation remains
  committed in PostgreSQL.

## When to revisit

- When losing a confirmation on process crash or burst overflow stops being acceptable — replace
  the in-memory queue with a **transactional outbox** in PostgreSQL (P17).
- When `notificationsRejected` is regularly above zero in normal operation (tune capacity, worker
  count, or mail throughput).
- When a second type of background job appears and a dedicated job runner becomes simpler than
  maintaining custom workers.
