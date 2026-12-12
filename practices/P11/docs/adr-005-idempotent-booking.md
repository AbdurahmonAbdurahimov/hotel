# ADR-005: a booking can be retried safely

## Status
Accepted (P11)

## Context
A client that does not receive a reply cannot tell whether its booking was made
(lost request, server crash before COMMIT, or committed booking with lost reply).
Retrying blindly in the third case triggers P09's exclusion constraint and returns
`409 Unavailable` for the guest's own room.

## Decision
A client may send an `Idempotency-Key` header with `POST /reservations`.
The server claims the key and makes the booking in ONE transaction (`idempotency_keys`
primary key). On collision:
- matching MD5 request hash (`guestName|guestEmail|room|checkIn|checkOut`) → `201` with the stored `reservation_id`
- different hash → `422 IdempotencyKeyReused`
- refused bookings (409/400) release the key so a later attempt can retry.

Clients retry with exponential backoff (100 ms base, 3200 ms ceiling), full jitter,
and a caller deadline (`with_backoff`).

## Consequences
- Retrying after a lost reply returns the booking the first attempt made.
- Costs an `idempotency_keys` table and 24-hour key retention.
- Complements (does not replace) P09's exclusion constraint.

## Rejected
- Checking whether a matching booking already exists (race-prone and ambiguous).
- Asking the client to query before retrying (no lookup endpoint in P11).
