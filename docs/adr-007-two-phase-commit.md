# ADR-007: a booking and its deposit commit together, with two-phase commit

## Status

Superseded by ADR-008.

## Context

From P12b a booking takes a deposit of 120 EUR a night from the guest's account. The accounts are in a
second PostgreSQL - the payments database - which commits on its own. Committing the two one after the
other leaves a moment in which half the job is done: in Step 2 (`docs/two-databases.md`) a crash in
that moment left booking R901 with no payment, and nothing anywhere recorded that the two belonged
together.

## Decision

- The app is the coordinator. A booking that took a deposit is committed with two-phase commit:
  `PREPARE TRANSACTION 'booking-R<n>'` on the hotel database and `'payment-R<n>'` on payments; then
  the decision, written to the `decisions` table in its own transaction; then `COMMIT PREPARED` on both.
- A no from either side - a declined deposit, a database that does not answer, a `PREPARE` that fails -
  means abort: everything that was asked is rolled back, nothing is booked, and the guest gets `402`
  (`DepositDeclined`) or `503` (`NotBooked`).
- Once the decision is written, nothing is undone. A `COMMIT PREPARED` that fails is finished later -
  never rolled back - and the guest is still told `201`.
- A request that took no deposit (a cancel, a retry answered from its `Idempotency-Key`) commits on the
  hotel database alone.
- `max_prepared_transactions` is `10` on the hotel database, its replica, and the payments database.
- The deposit is not given back when a guest cancels.

## Consequences

- No booking without its payment and no payment without its booking, even through a coordinator crash
  between phases (Step 5, `R105`).
- Every booking writes to disk five times instead of two: `0.6 ms` more at the median on this laptop
  (`1.4 ms` vs `0.8 ms`, `docs/two-phase-cost.md`), and an extra network round trip per write if the
  databases were on separate machines or in different cities.
- The locks are held for the whole exchange: while a booking is prepared, nobody can book that room
  for those nights and nobody can spend that guest's money.
- If the app dies between the phases, those rows stay locked (`blocked_by = {0}`, `pid IS NULL`) -
  with no error and no timeout - until somebody finishes them from the `decisions` table. There is no
  automatic recovery: somebody has to watch `pg_prepared_xacts` on both databases and finish every
  promise the `decisions` table decides.
- The confirmation email is queued before the commit, so a booking aborted at its last step can still
  have sent one. P12c's outbox fixes that.
- It works only because both databases are ours. A card company's system does not speak
  `PREPARE TRANSACTION`; for that, the answer is a saga (L06.4, P12c).

## Rejected

- **One after the other:** leaves half-finished bookings like R901 in Step 2 with no record linking
  the two halves.
- **One database for both:** the cheapest correct answer, and the right one if the hotel could keep
  the money in its own database. Here the payments database stands for a separate system.
- **A saga (commit each step, and undo by compensation when a later one fails):** holds no locks
  across two systems, but exposes half-finished states to others, and a compensating action can itself
  fail (L06.4).
