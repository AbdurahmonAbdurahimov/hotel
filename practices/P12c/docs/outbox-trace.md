# The confirmation that was owed

## Step 1: P12b's app, killed after the commit

Started the P12b application with `HOTEL_EMAIL_SECONDS=10` so the background email worker held the confirmation in memory for 10 seconds before completing.

1. Booked `R7` for Maya (`docs/requests/maya-r7.json`, `Idempotency-Key: step1-maya-1`):
   - Response: `HTTP/1.1 201 Created`
   - Body: `{"id":"R101","status":"Confirmed","notificationFailed":false}`
2. Checked `GET /stats` immediately after the commit:
   - `{"searches":0,"databaseQueries":3,"cacheHits":0,"cacheMisses":0,"notificationsAccepted":1,"notificationsRejected":0,"notificationsCompleted":0,"notificationsQueued":0}`
   - The email worker had popped the job and was sleeping inside `send_confirmation`.
3. Killed the process abruptly with `kill -9` before the 10-second email send finished.
4. Restarted the application normally and checked state:
   - `GET /stats`: `notificationsAccepted: 0`, `notificationsCompleted: 0`, `notificationsQueued: 0` — no confirmation was sent on startup or afterwards.
   - `GET /reservations/R101`: `200 OK` (`{"id":"R101","room":"R7","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed"}`).
   - `hotel` database `reservations`: `R101 | maya@example.com | R7 | 2026-11-12 | 2026-11-14 | Confirmed`.
   - `payments` database `accounts`: `maya@example.com | 260.00` (deposit of 240.00 already deducted from 500.00).

**What disappeared:** The confirmation email existed only in the killed process's RAM (`QueuedNotificationSender`). Both databases kept the reservation and the charge, the HTTP caller received `201 Created`, and nothing on disk remembered that Maya's confirmation email had never been sent.

## Step 2: the outbox

Replaced the in-memory notification queue with a transactional `outbox` table in `hotel`, a Redis Stream broker (`notes`, port `6380`, AOF `appendfsync always`), a background `OutboxRelay`, and an idempotent `EmailService` backed by the `emails` table.

### 2a. Booking while the broker is stopped

1. Stopped the `broker` container (`docker compose stop broker`) and started the app:
   - Log: `Email service: the broker did not answer - trying again every second.`
2. Booked `R7` for Maya (`docs/requests/maya-r7.json`, `Idempotency-Key: step2-maya-1`):
   - Response: `HTTP/1.1 201 Created` `{"id":"R101","status":"Confirmed","notificationFailed":false}`
   - Log: `Relay: the broker did not answer - trying again every second.`
   - `outbox`: `9001 | BookingConfirmed | R101 | f`
   - `emails`: `0 rows`
3. Started the broker (`docker compose start broker`):
   - Log:
     - `Email service: reading again.`
     - `Relay: publishing again.`
     - `Email for R101 sent (note 9001).`
   - `outbox`: `9001 | BookingConfirmed | R101 | t`
   - `emails`: `9001 | R101`

### 2b. Crash between publishing to the broker and marking the outbox row sent

1. Started the app with `HOTEL_CRASH_BEFORE_MARK=1` and booked `R7` for Nora (`docs/requests/nora-r7.json`, `Idempotency-Key: step2-nora-1`):
   - Response: `HTTP/1.1 201 Created` `{"id":"R102","status":"Confirmed","notificationFailed":false}`
   - Log: `HOTEL_CRASH_BEFORE_MARK: note 9002 is on the broker; stopping before marking it sent in the outbox.`
   - `outbox`: `9002` remained `sent = f` even though note `9002` was already appended to the Redis stream.
2. Restarted the app normally:
   - Log:
     - `Email for R102 sent (note 9002).`
     - `Note 9002 again: already handled, no second email.`
   - `outbox`: both `9001` (`R101`) and `9002` (`R102`) are `sent = t`.
   - `emails`: `2 rows` (`9001 -> R101`, `9002 -> R102`).
   - Broker stream: `XLEN notes` = `3` (note `9002` was published twice: at-least-once delivery), `XPENDING notes email` = `0`.

**Why nothing was lost and nothing was duplicated:** The outbox row committed in the same transaction as `reservations.status = 'Confirmed'`, so the broker outage and crash could not lose note `9001` or `9002`. Re-publishing `9002` created a third stream entry, and the `emails` primary key (`note_id`) turned at-least-once delivery into exactly-once email sending.
