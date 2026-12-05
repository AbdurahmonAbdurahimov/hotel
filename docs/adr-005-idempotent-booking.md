# ADR-005: a booking can be retried safely

## Status
Accepted (P11)

## Context
A client that does not receive a reply to `POST /reservations` cannot tell which of
three things happened: the request never reached the server, the server crashed
before `COMMIT`, or the booking committed and the reply was lost on the network.
Retrying blindly is safe in the first two cases and wrong in the third: P09's
exclusion constraint sees the room already booked — by the guest's own first
attempt — and refuses the retry with `409 Unavailable`, telling the guest her room
is taken while the hotel holds a confirmed booking in her name.

## Decision
A client may send an optional `Idempotency-Key` header on `POST /reservations`
(requests without the header keep the P10 behaviour).

The server claims the key in `idempotency_keys` (`key` PRIMARY KEY) and writes the
reservation inside **one PostgreSQL transaction**:
- If the key is new, the server runs the booking:
  - on `Accepted`, it stores `reservation_id` on the key row and commits (`201 Created`);
  - on a refused booking (`400` or `409`), it releases the key and rolls back so a corrected attempt can retry.
- If the key already exists (SQLSTATE `23505` unique violation, caught behind a `SAVEPOINT`), the server does not book again and compares the stored MD5 hash of `guestName|guestEmail|room|checkIn|checkOut`:
  - **same hash** → returns `201 Created` with the stored `reservation_id`;
  - **different hash** → returns `422 IdempotencyKeyReused` (`application/problem+json`) and rolls back.

Clients retry transient failures using `with_backoff`: exponential backoff from
`100 ms` doubling up to a `3200 ms` ceiling, full jitter (`0..ceiling`), and a
monotonic caller deadline measured across both attempts and sleeps.

## Consequences
- Retrying after a lost reply returns the original `201` booking instead of a false `409`, and two simultaneous attempts with the same key serialize on the primary key constraint in PostgreSQL.
- Costs an `idempotency_keys` table, one row per claimed attempt, and a cleanup job: keys are kept for **24 hours** (comfortably longer than any client retry window; deleting keys too early would turn a late retry back into a new booking).
- Covers database writes in one PostgreSQL database only; external calls such as a payment provider (P17) cannot share this single transaction.
- Complements rather than replaces P09's `reservations_no_overlap` exclusion constraint: the constraint prevents two guests from double-booking a room, while `Idempotency-Key` lets the same guest safely retry her own booking.

## Rejected
- **Checking whether a matching reservation already exists before inserting:** Subject to race conditions, travels over the same unreliable network, and is ambiguous when a guest legitimately books two stays.
- **Having the client query bookings before retrying:** In P11 there was no lookup endpoint, and a query before retry adds round trips and still cannot distinguish two identical intentions without a client-generated key.
