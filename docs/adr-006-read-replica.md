# ADR-006: reads that may be a moment old go to a replica

## Status
Accepted (P12)

## Context
Reads far outnumber writes. A PostgreSQL read replica can take `GET /rooms/availability`
(on cache miss) and `GET /reservations/{id}`, but asynchronous replication introduces
replication lag. A guest who books and immediately views her booking can be told `404`
while the replica is behind.

## Decision
- Writes and reads inside a write run on the primary.
- `GET /rooms/availability` (on cache miss) and `GET /reservations/{id}` route via
  `ReadYourWrites`:
  - Booking (`201`) and cancel (`204`) set the `hotel-wrote-at` cookie (5-second window).
  - Requests within 5 seconds of `hotel-wrote-at` read from `primary`.
  - All other reads go to `replica`, falling back to `primary` if the replica is unavailable.
  - Every read response includes `Hotel-Read-From: primary | replica`.

## Consequences
- A guest always sees her own booking and cancel on the device she wrote from.
- Other readers may see stale data up to the replica lag (and cached search results up to 30 s).
- If the primary is lost before replication, un-replicated bookings are lost.

## Rejected
- Keeping all reads on the primary.
- Synchronous replication (`synchronous_commit = remote_apply`), which blocks writes when the replica is down.
