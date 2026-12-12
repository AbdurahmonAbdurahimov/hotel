# The interleaving that double-books R7

## What I ran

`tools/race_http.py` sends two `POST /reservations` for room R7, 2026-11-12 to
2026-11-14, at the same moment: one for Maya, one for Omar.

```
Two bookings for R7, 2026-11-12 to 2026-11-14, sent at the same moment.

Maya -> 201 Created   {"id":"R101","status":"Confirmed","notificationFailed":false}
Omar -> 201 Created   {"id":"R102","status":"Confirmed","notificationFailed":false}

Confirmed reservations for R7 on 12-14 Nov: 2
DOUBLE BOOKED: the room has two confirmed reservations for the same nights.
```

## The interleaving, statement by statement

| # | Maya's request | Omar's request | What the database holds |
|---|---|---|---|
| 1 | `BEGIN` | | no confirmed reservation for R7 |
| 2 | `SELECT count(*)` -> 0 | | unchanged |
| 3 | | `BEGIN` | unchanged |
| 4 | | `SELECT count(*)` -> 0 | unchanged: Maya has inserted nothing yet |
| 5 | `INSERT R101` | | R101 exists, uncommitted and invisible to Omar |
| 6 | | `INSERT R102` | both rows exist, each invisible to the other |
| 7 | `COMMIT` | | R101 is now visible to everyone |
| 8 | | `COMMIT` | R101 and R102 are both Confirmed for the same nights |

Both requests read "no clash", and both were telling the truth when they read
it. The gap between step 2 and step 5 is the whole bug: the check and the save
are two separate statements, and another transaction fits between them.

## Which anomaly this is

Write skew. Each transaction reads a set of rows (the confirmed reservations
that overlap the stay), finds it empty, and then **inserts a different row**.
There is no lost update, because neither transaction overwrites the other's
row. Raising the isolation level to Repeatable Read does not stop it;
Serializable does stop it, by aborting one transaction with a serialization failure.

## The invariant this breaks

> A room never has two Confirmed reservations covering the same night.

## Why locking the reservation rows cannot fix it

`SELECT ... FOR UPDATE` locks the rows a query returns, and at step 2 there are
no overlapping reservations to lock. You cannot lock a row that does not exist yet.

## The four repairs, and what each one cost

| Repair | Did it stop the double booking? | What it cost |
|---|---|---|
| In-process lock | With one instance, yes. With two, no. | Worthless across multiple processes. |
| `SELECT ... FOR UPDATE` on a guard row | Yes | Loser waits for the winner's transaction to commit. |
| Optimistic version checking | Yes | Nobody waits, but the loser rolls back and retries. |
| Exclusion constraint | Yes | Covers one table only; app must map constraint violation to 409; existing conflicting rows must be cleaned up first. |

## What I kept

The exclusion constraint (`reservations_no_overlap`), with the pre-check left in front of it.
