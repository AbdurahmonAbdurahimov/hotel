# P03 design notes

## Why design before code
Low-level design decides the classes, what data and rules each class keeps, and who calls whom before we write code, so rules like date overlap live in one place (`DateRange.overlaps`) instead of being duplicated across the website and reception desk.

## Where the methods live
- `DateRange.overlaps` lives on `DateRange` because check-in/check-out night arithmetic belongs to the date range itself.
- `Reservation.blocks` lives on `Reservation` because only a `Confirmed` reservation for the matching room and overlapping dates blocks a new booking.
- `BookingService` coordinates the flow (`find_free_rooms`, `reserve`, `cancel`) by delegating to `DateRange`, `ReservationStore`, and `EmailSender`.

## Activity traces
1. Maya 12–14 Nov on free R7: valid dates (Yes) → no overlap (No) → create `R101`, save, send confirmation → `Accepted R101`.
2. Omar 13–15 Nov on R7 (after Maya): valid dates (Yes) → overlap with `R101` on night of 13th (Yes) → `Unavailable`.
3. Omar 15–15 Nov on R8: valid dates (`15 > 15` is No) → `InvalidDates`.

## Prediction
When Maya and Omar both book R7 for 12–14 Nov at the same moment with `slow_step_seconds=0.5`, both threads call `has_overlap` before either thread calls `save`, so both see R7 as free and both receive `Accepted`.

## The race
Running `python3 hotel_booking.py --race` confirms a double booking (`Confirmed reservations for R7 on 12-14 Nov: 2`). This happens because `BookingService.reserve` uses a non-atomic **check-then-act** sequence (`has_overlap` followed by `sleep` then `save`) without any lock or database constraint.

---

# P04 design notes

## Refactoring
Today we restructure the P03 code into modules (`domain.py`, `stores.py`, `notifications.py`, `booking.py`, `main.py`) without changing any externally visible behaviour for R1–R5.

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
- `tools/measure.py` benchmarks 1,000 searches and prints latency + `GET /stats` delta.

---

# P09 design notes

## Concurrency fix
- Replaced row-count IDs with `reservation_ids` sequence (`nextval`) in PostgreSQL and locked counter in `InMemoryReservationStore`.
- Enforced `reservations_no_overlap` GiST exclusion constraint in PostgreSQL (`db/init.sql`) and `threading.Lock` + overlap check inside `InMemoryReservationStore.save`.
- `BookingService.reserve` catches `OverlapRejected` and returns `Unavailable` (`409 Conflict`).
- 19 green checks (8 behaviour + 3 architecture + 7 API + 1 store overlap test).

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
- 26 green checks (22 from P10 + 4 P11 idempotency & retry tests).

---

# P12 design notes

## Read replica & read-your-writes
- Added `GET /reservations/{id}` and `BookingService.find_reservation`.
- Added `hotel_booking/api_reads.py` (`ReadFrom`, `ReadAnswer`, `ReadYourWrites`) using the `hotel-wrote-at` cookie with a 5-second read-your-writes window.
- `GET /rooms/availability` (on cache miss) and `GET /reservations/{id}` route to `primary` within 5 s of a write and to `replica` otherwise (falling back to `primary` if the replica is unreachable), reporting `Hotel-Read-From`.
- 30 green checks (26 from P11 + 4 P12 read-replica tests).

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
