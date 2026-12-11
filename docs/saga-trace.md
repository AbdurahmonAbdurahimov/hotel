# Booking saga trace

## Step 3: happy path and declined deposit

Replaced P12b's two-phase commit with `BookingSaga` (`hotel_booking/api_saga.py`) across the `hotel` database and the separate card company (`payments` database, `CardCompany`). Each step in the hotel database is a short local transaction; each call to the card company is idempotent by `request_id` (`c-<id>` for charge, `r-<id>` for refund).

1. **Maya books `R7` (`docs/requests/maya-r7.json`, `Idempotency-Key: step3-maya-1`):**
   - Response: `HTTP/1.1 201 Created` `{"id":"R101","status":"Confirmed","notificationFailed":false}`
   - `reservations`: `R101 | maya@example.com | R7 | 2026-11-12 | 2026-11-14 | Confirmed`
   - `saga_runs`: `R101 | done | 240.00 | c-R101 | (null) | Booked`
   - `charges` (`payments` DB): `c-R101 | R101 | maya@example.com | charge | 240.00`
   - `accounts` (`payments` DB): `maya@example.com | 260.00` (500.00 − 240.00)
   - `outbox` / `emails`: note `9001` (`BookingConfirmed` for `R101`) marked `sent = t` and delivered once.

2. **Ali tries to book `R7` (`docs/requests/ali-r7.json`, `Idempotency-Key: step3-ali-1`, balance 100.00 < 240.00):**
   - Response: `HTTP/1.1 402 Payment Required` `{"title":"DepositDeclined","status":402,"detail":"The deposit for this stay could not be taken."}`
   - `reservations`: `R102 | ali@example.com | R7 | 2026-11-25 | 2026-11-27 | Cancelled` (the `Pending` hold was released immediately).
   - `saga_runs`: `R102 | compensated | 240.00 | c-R102 | (null) | DepositDeclined | deposit declined`
   - `charges` (`payments` DB): `c-R102 | R102 | ali@example.com | declined | 0.00`
   - `accounts` (`payments` DB): `ali@example.com | 100.00` (no money taken, no refund needed).

## Step 4: crash after charge, pending lock protection, withdrawn room, and refused refund

1. **Crash right after the card charge (`HOTEL_CRASH_AFTER_CHARGE=1`):**
   - Sent `POST /reservations` with `docs/requests/nora-r8.json` (`Idempotency-Key: step4-nora-1`).
   - App log: `HOTEL_CRASH_AFTER_CHARGE: c-R103 was charged; stopping before saga_runs leaves room_reserved.`
   - Process exited immediately (`os._exit(1)`), dropping the HTTP connection.
   - Database state right after the crash:
     - `reservations`: `R103 | nora@example.com | R8 | 2026-11-14 | 2026-11-16 | Pending`
     - `saga_runs`: `R103 | room_reserved | 240.00 | c-R103`
     - `charges` (`payments` DB): `c-R103 | R103 | nora@example.com | charge | 240.00`
     - `accounts`: `nora@example.com | 260.00`

2. **The `Pending` hold still prevents a double booking while the app is down:**
   - Executed an overlapping `INSERT` for `R8` (`2026-11-15` to `2026-11-17`) directly in PostgreSQL:
     ```
     ERROR:  conflicting key value violates exclusion constraint "reservations_no_overlap"
     DETAIL:  Key (room, daterange(check_in, check_out, '[)'::text))=(R8, [2026-11-15,2026-11-17))
              conflicts with existing key (room, daterange(check_in, check_out, '[)'::text))=(R8, [2026-11-14,2026-11-16)).
     ```
   - Because `reservations_no_overlap` covers `WHERE (status IN ('Pending', 'Confirmed'))`, nobody could steal `R8` during the outage — without holding any database locks (`pg_prepared_xacts` is not used).

3. **Room withdrawn and card closed before recovery:**
   - Took `R8` out of service (`UPDATE rooms SET in_service = false WHERE number = 'R8'`) and closed Nora's card (`UPDATE accounts SET closed = true WHERE guest_email = 'nora@example.com'`).
   - Restarted the app normally. Startup recovery (`saga.resume_unfinished()`) ran before serving traffic:
     - Re-sent `charge("c-R103", ...)` -> idempotent on `charges.request_id`, returned `CHARGED` without taking another 240.00 (`nora@example.com` stayed at `260.00`).
     - Moved `R103` from `room_reserved` -> `charged`.
     - Checked `can_confirm("R103")` -> `False` because `R8` is out of service.
     - Released `R103` (`status = 'Cancelled'`), released its idempotency key, and moved `saga_runs` to `compensating` (`refund_request = 'r-R103'`, `outcome = 'RoomWithdrawn'`).
     - Called `refund("r-R103", "c-R103", ...)` -> refused because Nora's card is closed.
     - Moved `saga_runs` from `compensating` -> `stuck` with note `refund r-R103 refused: the card is closed`.
   - Startup log: `Recovery: R103 was room_reserved, now stuck.`

4. **The operator in-tray (`SELECT reservation_id, state, outcome, note FROM saga_runs WHERE state NOT IN ('done', 'compensated')`):**
   ```
    reservation_id | state |    outcome    |                   note
   ----------------+-------+---------------+-------------------------------------------
    R103           | stuck | RoomWithdrawn | refund r-R103 refused: the card is closed
   ```
   - `R103` is `Cancelled`, `charges` has exactly one charge `c-R103` (`240.00`), and Nora's `240.00` owed refund is explicitly visible in the in-tray for manual follow-up rather than silently dropped or blocking database locks.

5. **What Nora is owed, and who has to pay it:** Nora is owed her 240.00 EUR deposit. The card company has already taken it and will not refund to a closed card, so the hotel has to pay it back some other way, for example by bank transfer. A person at the front desk or in accounts works from the in-tray: they contact Nora, pay her, and then close the run by hand. No code can finish this step, which is why the run is `stuck` and not `compensated`.

## Re-check on 2026-12-11: the same failure with an open card

Run on the current code to see the other side of Step 4: the refund that *can* be made.

- Started the app with `HOTEL_CRASH_AFTER_CHARGE=1` and booked R8, 24–26 Nov, for a guest with 500.00 (`guest5R8@example.com`). No answer came back, and the app stopped: `c-R113 was charged; stopping before saga_runs leaves room_reserved.` R113 was `Pending`, its run at `room_reserved`, and the balance 260.00.
- Took R8 out of service and started the app normally: `Recovery: R113 was room_reserved, now compensated.`
- R113 is `Cancelled`, and its run is `compensated | RoomWithdrawn`. The card company holds one charge `c-R113` (240.00) and one refund `r-R113` (240.00), and the balance is back to 500.00. The in-tray is empty.
- R8 was put back in service afterwards.
