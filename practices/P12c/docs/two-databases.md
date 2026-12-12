# Two databases, one booking

## One after the other (Step 2)

Omar books R8 for the night of 24 December: booking R901 and a deposit of 120 EUR.

| Moment | Hotel database | Payments database |
|--------|----------------|-------------------|
| Both pieces of work done | R901 written, not committed | 120 taken from Omar, payment written, not committed |
| The hotel database commits | R901 committed: everybody can see it | still not committed |
| The app dies before the second COMMIT | R901 Confirmed | the transaction is rolled back: no payment, Omar still has 500.00 |

A booking with no payment. Nothing anywhere records that the two belonged together, so nothing will
ever finish the second half. The only repair is by hand - `DELETE FROM reservations WHERE id = 'R901'` -
and only if somebody notices.

## Promises first (Step 2)

The same booking, R902, with `PREPARE TRANSACTION` instead of `COMMIT`.

| Moment | Hotel database | Payments database |
|--------|----------------|-------------------|
| Both prepared | booking-R902: nobody can see it | payment-R902: Omar still shows 500.00 |
| Both psql sessions closed | still prepared | still prepared |
| Decision written | decisions: R902 commit | - |
| COMMIT PREPARED on both | R902 Confirmed | 120.00 taken, Omar has 380.00 |

The promises outlived the sessions that made them. Whoever comes back - you, or a restarted
coordinator - can finish the job, because each side is still holding its half.

## Stuck in the blocking window (Step 5)

With `HOTEL_CRASH_BETWEEN_PHASES=1`, Maya books R7 for 12-14 November (R105, deposit 240 EUR). The
app dies with `os._exit(1)` right after writing `('R105', 'commit')` to `decisions` and before
sending `COMMIT PREPARED` to either database.

| Moment | Hotel database | Payments database | Omar's request (R7, 13-15 Nov) |
|--------|----------------|-------------------|--------------------------------|
| App dies between phases | `booking-R105` prepared; `decisions` has `R105 commit` | `payment-R105` prepared; Maya still shows 260.00 | - |
| App restarted normally; Omar posts | `pid 193` waits on `Lock / transactionid`, `blocked_by = {0}`; 6 locks with `pid IS NULL` (`reservations`, `reservations_pkey`, `reservations_no_overlap`, `reservation_ids`, `transactionid`) | 4 locks with `pid IS NULL` (`accounts`, `accounts_pkey`, `payments`, `transactionid`) | hangs with no error and no timeout |
| `COMMIT PREPARED` on both by hand | R105 Confirmed; 0 prepared xacts | 240.00 taken, Maya has 20.00, Omar stays 380.00; 0 prepared xacts | immediately returns `409 Conflict` (`Unavailable`) |

While the coordinator is gone between phase 1 and phase 2, neither database can unilaterally commit
or roll back its prepared transaction: PostgreSQL holds all locks with `pid IS NULL` (`blocked_by =
{0}`), blocking any overlapping booking for R7 (and any spend on Maya's account) until an operator
checks `decisions` and finishes both promises by hand.

