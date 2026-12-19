# P03 design notes

## Why design before code
Low-level design decides the classes, what data and rules each class keeps, and who calls whom before we write code, so rules like date overlap live in one place (`DateRange.overlaps`) instead of being duplicated across the website and reception desk.

## Where the methods live
- `DateRange.overlaps` lives on `DateRange` because check-in/check-out night arithmetic belongs to the date range itself.
- `Reservation.blocks` lives on `Reservation` because only a `Confirmed` reservation for the matching room and overlapping dates blocks a new booking.
- `Reservation.cancel()` lives on `Reservation` because cancelling only changes the reservation's own status, from Confirmed to Cancelled, and nothing else has to know how.
- `ReservationStore.has_overlap()` lives on `ReservationStore` because only the store can see every reservation, so only it can say whether any of them blocks this room for these nights.
- `BookingService` coordinates the flow (`find_free_rooms`, `reserve`, `cancel`) by delegating to `DateRange`, `ReservationStore`, and `EmailSender`.

## Activity traces
1. **Omar, R7, 13–15 Nov** (Maya has 12–14). First diamond: is check-out after check-in? Yes. Second diamond: does a Confirmed booking share a night? Yes, the 13th. The request ends at "Unavailable · save nothing".
2. **Nora, R7, 14–16 Nov** (Maya has 12–14). First diamond: Yes. Second diamond: No, because Maya's last night is the 13th and Nora's first night is the 14th. The request is saved as Confirmed, the email is sent, and it ends at "Accepted R102".
3. **Omar, R8, 15–15 Nov.** First diamond: is check-out after check-in? No, 15 is not after 15. The request ends at "InvalidDates · save nothing", and the second diamond is never reached.

## Prediction
Before running the demo: Nora asks for R7 on 14–16 Nov while Maya holds 12–14. They share no night, because check-out day 14 is free, so I expect `Nora books R7 14-16 Nov: Accepted R102`: R102 because R101 is Maya's.
Result: the demo printed exactly that line.

## The race
Prediction: if Maya and Omar book R7 for 12–14 Nov at the same moment, R7 will end up with **2** Confirmed reservations.

What happened: both requests were Accepted (R101 and R102), and R7 had 2 Confirmed reservations for the same nights, which breaks R3. The problem sits between `has_overlap()` and `save()` in `reserve`: both requests checked before either one saved, so each acted on an answer that was already out of date (check, then act).

Observed with the P03 program (`python hotel_booking.py --race`, commit `e4ebf4c`), re-run on 2026-12-11 with the same result. Since P09 the database refuses the second save, so today `python main.py --race` prints `Confirmed reservations for R7 on 12-14 Nov: 1` and `Only one guest has R7.`

---

# P04 design notes

## Refactoring
A refactoring changes the structure of the code (names, files, which class depends on what) without changing what the program does. Today we restructure the P03 code into modules (`domain.py`, `stores.py`, `notifications.py`, `booking.py`, `main.py`) without changing any externally visible behaviour for R1–R5.

Must stay the same:
- The tests from Step 2: all 6 still pass after every move.
- The demo output: the same nine lines as in P03.
- The race demo: still "Double booking!", because refactoring does not fix bugs.

*(File names as at P04, commit `dd6db3f`. P06 later moved them into the `rooms/`, `reservations/`, `payments/` and `notifications/` packages.)*

## What our code breaks
In P03, `BookingService` violated:
- **Dependency Inversion Principle (DIP)**: `BookingService` depended directly on concrete `ReservationStore` and `EmailSender` instead of abstractions (`Protocol`s).
- **Open/Closed Principle (OCP)**: Adding SMS confirmations or PostgreSQL storage required editing `BookingService`.

## Proof
- `python3 -m unittest -v` runs 8 tests (6 locking P03 behaviour + R6 failed confirmation + SMS without changing `BookingService`) — all pass.
- `python3 main.py --demo` prints the exact 9 demo lines from P03.
- `python3 main.py --race` still shows the double booking (concurrency is fixed in P09).

---

# P06 design notes

## Before
- Tests: 8 green behaviour tests (`test_booking_service.py`).
- Demo: prints the 9 expected booking/search/cancel lines.
- Race: still double-books R7 (`Confirmed reservations for R7 on 12-14 Nov: 2`).

## Modules
- Split `hotel_booking` into four bounded-context packages matching `docs/contexts.md`:
  - `hotel_booking.rooms` (public: `Room`, `RoomCatalog`; internal: `InMemoryRoomCatalog`)
  - `hotel_booking.reservations` (public: `BookingService`, `BookingResult`, `Reservation`, `DateRange`, `Guest`, `ReservationStatus`, `ReservationStore`; internal: `InMemoryReservationStore`)
  - `hotel_booking.payments` (public: `PaymentService`, `PaymentStatus`; internal: `SimulatedPaymentService`)
  - `hotel_booking.notifications` (public: `Confirmation`, `NotificationSender`; internal: `EmailNotificationSender`, `SmsNotificationSender`)
- `main.py` is the only application file that imports `.internal` modules.
- *Names as at P06, commit `0b8142e`. Since then:*
  - P12b/P12c replaced `PaymentService`/`PaymentStatus` with `CardCompany`, `ChargeStatus` and `RefundStatus`, used by the booking saga (`api_saga.py`) rather than by Reservations.
  - Rooms gained `FrontDesk`.
  - Notifications gained `outbox.py`, `broker.py` and `email_service.py`, which the first border rule also forbids.
  - The draw.io page "Modules" shows the current names.

## Architecture rules
- Enforced via `pyproject.toml` (`import-linter`) and `test_architecture.py`:
  1. `reservations` uses only public contracts of other modules (never `.internal`).
  2. `rooms` depends on no other module.
  3. `payments` and `notifications` never depend on `reservations`.

## Broken on purpose
- Importing `EmailNotificationSender` from `hotel_booking.notifications.internal` inside `hotel_booking/reservations/booking.py` immediately failed the first border check (`reservations` importing `notifications.internal`); reverted afterwards.

## After
- Tests: 11 green checks (8 behaviour tests + 3 architecture border checks).
- Demo: identical 9 lines as Before.
- Race: identical double-booking behaviour (addressed in P09).

---

# P07 design notes

## API decisions
- Three HTTP endpoints (`GET /rooms/availability`, `POST /reservations`, `DELETE /reservations/{id}`) plus `GET /openapi.yaml` live in `hotel_booking/api.py` outside the four modules.
- Errors use RFC 9457 Problem Details (`application/problem+json`) with five titles: `Unavailable`, `InvalidDates`, `UnknownRoom`, `InvalidRequest`, `NotFound`.
- Search uses cursor pagination (`limit`, `after`, `next`).

## API tests
- `test_api.py` runs 4 HTTP-in/HTTP-out tests via FastAPI `TestClient` against `InMemoryReservationStore` (no Docker needed for unit/API tests).

## After
- 15 green checks (8 behaviour + 3 architecture border checks + 4 API tests).
- `PostgresRoomCatalog` and `PostgresReservationStore` persist rooms and reservations in PostgreSQL 18 via Docker Compose.

---

# P08 design notes

## Cache rule
- Only `GET /rooms/availability` reads/writes the Redis cache (`availability:v{version}:{checkIn}:{checkOut}`, TTL 30s).
- `POST /reservations` and `DELETE /reservations/{id}` never read the cache; they always check PostgreSQL and call `cache.invalidate()` (`INCR availability:version`) after the unit of work commits.

## After
- 17 green tests (8 behaviour + 3 architecture border checks + 6 API tests).
- `tools/measure.py` benchmarks 1,000 searches and prints latency + `GET /stats` delta. No cache: 5.9 ms average, 13.1 ms p95, 2,000 queries. With the cache: 1.3 ms average, 2.1 ms p95, 2 queries (`docs/cache-experiment.md`).
- Stale result: before invalidation, a search within the 30 s TTL still showed R7 after it was booked. Fixed by raising `availability:version` on every successful POST and DELETE, so older keys are never read again.

---

# P09 design notes

## Concurrency fix
- Replaced row-count IDs with `reservation_ids` sequence (`nextval`) in PostgreSQL and locked counter in `InMemoryReservationStore`.
- Enforced `reservations_no_overlap` GiST exclusion constraint in PostgreSQL (`db/init.sql`) and `threading.Lock` + overlap check inside `InMemoryReservationStore.save`.
- `BookingService.reserve` catches `OverlapRejected` and returns `Unavailable` (`409 Conflict`).
- 19 green checks (8 behaviour + 3 architecture + 7 API + 1 store overlap test).
- Re-checked on 2026-12-11 on the current code: two funded guests booked R8 for 20–22 Nov at the same moment. One got `201 R111`, the other `409 Unavailable`, and the loser was not charged.

---

# P10 design notes

## Async notifications
- Added `QueuedNotificationSender` with bounded queue (`capacity=10`, `workers=1`) and non-blocking `put_nowait`.
- `GET /stats` reports `notificationsAccepted`, `notificationsRejected`, `notificationsCompleted`, `notificationsQueued` when `notification_counts` is wired.
- `main.py` drains the queue on shutdown (`notifications.close(drain=True)`).
- 22 green checks (all 19 from P09 + 3 queue tests).

---

# P11 design notes

## Idempotency & Retries
- Added `IdempotencyStore` & `KeyClaim` (`hotel_booking/reservations/idempotency.py`), backed by `InMemoryIdempotencyStore` and `PostgresIdempotencyStore` (`idempotency_keys` table in `db/init.sql`).
- `POST /reservations` reads optional `Idempotency-Key`, hashes `guestName|guestEmail|room|checkIn|checkOut` with MD5, returns `201` on repeat, `422 IdempotencyKeyReused` on mismatched payload, and releases the key when a booking is refused.
- Added `with_backoff` (`hotel_booking/api_retry.py`) with exponential backoff, full jitter, and deadline.
- Step 1, before the fix: Maya's retry of her own booking got `409 Unavailable`. The first request had already booked R7, so her retry clashed with her own room.
- The duplicate-key error now means "this key was already claimed": `claim()` turns the unique violation on `idempotency_keys` into `KeyClaim(False, …)`. The same body gets the original reservation back; a different body gets `422 IdempotencyKeyReused`.
- 26 green checks (22 from P10 + 4 P11 idempotency & retry tests).
- Re-checked on 2026-12-11: the same key sent twice returned `201 R109` both times, and that key with another body returned `422`.

---

# P12 design notes

## Read replica & read-your-writes
- Added `GET /reservations/{id}` and `BookingService.find_reservation`.
- Added `hotel_booking/api_reads.py` (`ReadFrom`, `ReadAnswer`, `ReadYourWrites`) using the `hotel-wrote-at` cookie with a 5-second read-your-writes window.
- `GET /rooms/availability` (on cache miss) and `GET /reservations/{id}` route to `primary` within 5 s of a write and to `replica` otherwise (falling back to `primary` if the replica is unreachable), reporting `Hotel-Read-From`.
- Why the refresh said 404 when the booking existed: the page read from the replica a few milliseconds after the booking committed on the primary. The replica had not replayed that insert yet, so for it R101 did not exist (replica lag, `docs/replica-lag.md`).
- 30 green checks (26 from P11 + 4 P12 read-replica tests).
- Re-checked on 2026-12-11: right after booking R111, the writer's `hotel-wrote-at` cookie read it from the primary (`Hotel-Read-From: primary`); a reader without the cookie got it from the replica.

---

# P12b design notes

## Two-phase commit across two databases
- Added a separate `payments` PostgreSQL service (`db/payments.sql`: `accounts`, `payments`) and enabled `max_prepared_transactions=10` on `db`, `replica`, and `payments`.
- Added the coordinator decision log table `decisions` to `db/init.sql`.
- Extended `PaymentStatus` with `UNAVAILABLE` and `PaymentService.take_deposit` with `guest_email`; replaced `SimulatedPaymentService` with `InMemoryPaymentService` and `PostgresPaymentService`.
- `BookingService.reserve` charges `120 EUR * stay.nights()` before saving; `hotel_booking/api.py` maps `DepositDeclined` to `402` and `PaymentsUnavailable` to `503 NotBooked` (`docs/openapi.yaml` bumped to `1.5.0`).
- Added `hotel_booking/api_commit.py` (`TwoPhaseCommit`, `PostgresParticipant`, `PostgresDecisionLog`) wired into `main.py` with `HOTEL_CRASH_BETWEEN_PHASES=1` support.
- Measured 2PC cost with `tools/commit_cost.py`: `0.8 ms` vs `1.4 ms` median (`+0.6 ms`, `docs/two-phase-cost.md`); traced crash-between-phases lock blocking (`blocked_by = {0}`) and manual recovery (`docs/two-databases.md`, `docs/adr-007-two-phase-commit.md`).
- 34 green checks (31 unit/API/commit tests + 3 architecture border checks / `lint-imports` 3 kept, 0 broken).
- Re-checked on 2026-12-11 by running commit `4b75ac0`: 34 tests pass, `lint-imports` 3 kept, the contract is at `1.5.0`, and there are seven ADRs.
- *Since P12c:* ADR-008 replaced two-phase commit with the booking saga. So `hotel_booking/api_commit.py`, `tools/commit_cost.py`, `test_commit.py` and the `decisions` table are no longer in the tree; they live in commit `4b75ac0`. `max_prepared_transactions=10` is still set on all three servers.
- Open question for the hotel manager, found on 2026-12-11: cancelling a booking (`DELETE /reservations/{id}`) frees the room but does **not** refund its deposit. Maya's two test bookings, R105 and R106, were cancelled and her 480 EUR stayed charged. `docs/contexts.md` says only that a Paid deposit *can* be refunded; whether a cancellation *should* refund it is a policy decision, not yet made.

---

# P12c design notes

## Outbox, saga, and version vectors
- **Transactional outbox (`hotel_booking/notifications/outbox.py`, `broker.py`, `email_service.py`):**
  - Replaced the in-memory `QueuedNotificationSender` in `main.py` with `OutboxNotificationSender`, which inserts a `BookingConfirmed` row into `outbox` inside the same database transaction that confirms the reservation (no `try/except`).
  - Added a durable Redis Stream `broker` (`redis:8`, port `6380`, `--appendonly yes --appendfsync always`), `OutboxRelay` (`FOR UPDATE SKIP LOCKED`, `HOTEL_CRASH_BEFORE_MARK=1`), and idempotent `EmailService` backed by `emails(note_id PRIMARY KEY)`.
  - Verified broker outage recovery and crash-before-mark redelivery (`XLEN notes = 3`, `XPENDING = 0`, 2 unique rows in `emails`) in `docs/outbox-trace.md`.
- **Booking saga (`hotel_booking/api_saga.py`, `CardCompany`, `FrontDesk`):**
  - Removed P12b two-phase commit (`api_commit.py`, `test_commit.py`, `tools/commit_cost.py`, `decisions` table).
  - Split booking into `Pending` hold (`reservations_no_overlap` covers `Pending` and `Confirmed`), external idempotent `CardCompany.charge`/`refund` (`c-<id>` / `r-<id>`), and local `confirm`/`release` driven by `saga_runs`.
  - Verified `HOTEL_CRASH_AFTER_CHARGE=1` startup recovery (`Recovery: R103 was room_reserved, now stuck.`), `Pending` exclusion constraint protection, idempotent charge replay (no double charge), and the operator in-tray query in `docs/saga-trace.md`.
- **Version vectors (`hotel_booking/reservations/versions.py`, `PUT /reservations/{id}/special-request`):**
  - Added `special_request`, `version` (`jsonb`), and `clashes` table; `compare` and `advance` distinguish `VersionStale` (409) from `EditClash` (409, keeps saved request and records the competing edit in `clashes`).
  - Bumped `docs/openapi.yaml` to `1.6.0` and documented Step 5 in `docs/clash-report.md`.
- **Which job would move inside one database if the hotel could keep its own money:**
  - **The booking and its deposit.** Today it needs a saga only because the guest's card lives at an external card company we do not control. If the hotel held guest account balances in its own database, taking the deposit and confirming the reservation would belong in a single local ACID transaction — avoiding both 2PC's blocking window and a saga's intermediate states and compensation failures.
- **Verification:** 48 unit/API/outbox/saga/version/architecture tests OK (`python -m unittest`), `lint-imports` 3 contracts kept, 0 broken, and ADR-008 (`docs/adr-008-sagas-and-one-database.md`, superseding ADR-007).
- Re-checked on 2026-12-11 on the current code: crash after the charge, then recovery with the room withdrawn and an open card, ended `compensated` with one charge and one refund (`docs/saga-trace.md`). The three special-request edits answered 200, 409 VersionStale and 409 EditClash, and the booking's confirmation went through the outbox once (`docs/clash-report.md`). The brief expects 45 tests plus 3 contracts; the project has 49 tests, because it has extra tests beyond the brief's.

---

# P13 design notes

## Service-boundary design studio
- **First thing to agree on before releasing Notifications alone:** Both teams must freeze and contract-test the `BookingConfirmed` note schema on the `broker` stream (`note`, `event`, `reservation`, `payload` with `reservationId`, `guestEmail`, `room`, `checkIn`, `checkOut`) and move the `emails` table out of `db` into Notifications' own database so no shared table remains.
- **Evidence & decision:** Recorded store inventory, 3-architecture comparison, ownership map, and broker/payments outage behaviour in `docs/service-boundaries.md`; added S7 to `docs/quality-scenarios.md`; scored the options in `docs/scorecard.md`; drew `Service boundaries` in `docs/diagrams.drawio`; and captured the decision in `docs/adr-009-notifications-service.md`.
