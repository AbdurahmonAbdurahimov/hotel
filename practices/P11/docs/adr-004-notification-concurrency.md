# ADR-004: Send confirmation emails from a bounded queue

- Status: accepted
- Date: 2026-11-14
- Supersedes: nothing. Extends ADR-003 (the booking rule in the database).

## Context

Sending the confirmation email inside the booking request made a 4 ms booking take a full second
(`docs/queue-trace.md`). The guest waits for a mail server for no reason: the room is already
theirs the moment the reservation is committed.

An unbounded queue trades a slow request for an unbounded memory leak.

## Decision

Send confirmations from a **bounded in-memory queue** drained by a background worker.

- The queue holds 10 jobs (`capacity=10`) and there is 1 worker (`workers=1`).
- When the queue is full a job is **refused and counted**, not waited for. The booking still succeeds.
- Four counters are published on `GET /stats`: `notificationsAccepted`, `notificationsRejected`,
  `notificationsCompleted`, `notificationsQueued`.
- Stopping the app drains the queue (`close(drain=True)`) before the worker stops.

## Alternatives considered

- **No queue**: every guest waits a second for a mail server.
- **An unbounded queue**: memory grows until the process dies.
- **An actor per room**: moves the booking rule out of the database.
- **A reactive pipeline / fork-join / structured concurrency / STM**: wrong fit or unnecessary complexity for one background stage.

## Consequences

- Bookings answer in milliseconds and no longer depend on the mail server being up.
- Under a burst, excess notifications are refused and counted (`notificationsRejected`).
- Clean shutdown drains the queue; `kill -9` loses queued items.

## When to revisit

- When a lost confirmation stops being acceptable (transactional outbox in P17).
- When `notificationsRejected` is regularly above zero.
