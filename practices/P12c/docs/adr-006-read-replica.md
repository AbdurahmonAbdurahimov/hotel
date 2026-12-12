# ADR-006: reads that may be a moment old go to a replica

## Status
Accepted (P12)

## Context
The hotel app previously sent every read and every write to one PostgreSQL server.
Reads far outnumber writes: every booking is preceded by searches, and guests
refresh their booking page. A second PostgreSQL server that streams changes from
the primary (a replica) can take read load off the primary, but asynchronous
replication copies changes a moment later. Measured in `docs/replica-lag.md`,
the replica ran about 2 ms behind when idle and up to ~105 ms behind straight
after a 200,000-row write burst. A guest who books and refreshes within that lag
window is told `404 NotFound` for a booking that genuinely exists.

## Decision
Writes, and every read inside a write, go to the primary: the overlap pre-check,
the `Idempotency-Key` claim, and the `INSERT` / `UPDATE` all run in one
transaction on the primary.

Reads that may be a moment old go to the replica:
- `GET /rooms/availability` (on a Redis cache miss)
- `GET /reservations/{id}`

Except for a guest who has just written:
- A successful booking (`201`) or cancellation (`204`) sets the `HttpOnly` cookie
  `hotel-wrote-at` (5-second `Max-Age`).
- For 5 seconds after `hotel-wrote-at` (configurable via `HOTEL_READ_YOUR_WRITES_SECONDS`,
  ~50x the worst measured burst lag), `ReadYourWrites` routes that client's reads
  to the primary.
- If the replica is stopped, restarting, or refuses connections, `reads()` catches
  `OperationalError` and falls back to the primary.
- Every database-backed read includes `Hotel-Read-From: primary` or `replica`.
- Replication stays asynchronous (`synchronous_commit` is not set to wait for the replica).

## Consequences
- The replica handles all uncached reads except those from clients that wrote in
  the last 5 seconds. A guest always sees her own booking and cancellation on
  the device she made them from.
- Other readers (or the same guest on a second device without the cookie) may see
  data behind by up to the replica lag.
- **30-second cache consequence:** A search by another guest that misses Redis
  immediately after a booking can read the replica before it has replayed the
  booking and store that stale room list in Redis for up to the 30-second TTL
  (which even the booking guest will hit on subsequent searches, since searches
  check Redis before the database). The booking rule is still safe because
  `POST /reservations` checks the primary's exclusion constraint and returns `409`.
- Five seconds is an assumption; if the replica lags by more than 5 seconds (e.g.,
  recovering after downtime), a guest's read can return to the replica too early.
- If the primary crashes before streaming recent WAL records, committed bookings
  that had not reached the replica yet are lost if the replica is promoted.

## Rejected
- **Every read on the primary:** Always fresh, but the replica does no work and
  read traffic continues competing with booking transactions.
- **Synchronous replication (`synchronous_commit = remote_apply`):** Eliminates
  stale reads, but adds replication round-trip latency to every booking and
  blocks all `COMMIT`s whenever the replica stops (`docs/replica-lag.md` Step 5),
  causing client timeouts while leaving bookings silently committed once the
  replica returns.
- **Tracking primary WAL LSN per write in the cookie:** Exact without guessing a
  time window, but requires querying the replica's replay LSN on reads; unnecessary
  while a 5-second window comfortably exceeds measured lag.
