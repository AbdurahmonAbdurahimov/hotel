# ADR-003: Protect the booking rule in the database

- Status: accepted
- Date: 2026-11-09
- Supersedes: nothing. Extends ADR-001 (the modular monolith) and ADR-002 (the cache).

## Context

The booking rule is: a room never has two Confirmed reservations covering the
same night. Until now that rule lived only in `BookingService.reserve`, which
checks for an overlap and then saves. With two requests at the same moment,
write skew allows both to read "no clash", insert, and commit.

## Decision

Enforce the rule in PostgreSQL with an exclusion constraint:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE reservations
    ADD CONSTRAINT reservations_no_overlap
    EXCLUDE USING gist (
        room WITH =,
        daterange(check_in, check_out, '[)') WITH &&
    ) WHERE (status = 'Confirmed');
```

Keep the existing pre-check in `BookingService.reserve`. When the constraint
fires, the Reservations module turns the violation into `OverlapRejected`,
which the API maps to `409 Unavailable`.

## Alternatives considered

- **An in-process lock**: works for one instance, fails across two instances.
- **`SELECT ... FOR UPDATE` on a guard row**: serializes every booking for a room.
- **Optimistic version checking**: requires retry loops on every write path.
- **Serializable isolation**: requires retry handling on every transaction.

## Consequences

- The rule holds regardless of which code path or instance writes a reservation.
- `PostgresReservationStore.save` uses a SAVEPOINT (`begin_nested`) and maps
  `reservations_no_overlap` `IntegrityError` to `OverlapRejected`.
- `db/init.sql` uses a `reservation_ids` sequence (`nextval`) instead of counting rows.

## When to revisit

- When a second rule needs protecting across multiple tables.
- When GiST index maintenance shows up in write benchmarks.
