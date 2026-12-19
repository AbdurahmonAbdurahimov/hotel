# Notifications as a clean module (P14)

## Reaches into Notifications

| Code | What it touches | Whose table | Why it matters |
|---|---|---|---|
| `notifications/outbox.py` | `INSERT INTO outbox` | The booking's | Runs inside the booking's transaction. Notifications cannot leave with it. |
| `notifications/outbox.py` | `SELECT ... FROM outbox`, `UPDATE outbox` | The booking's | The relay. It reads the booking's rows and marks them sent. |
| `notifications/email_service.py` | `INSERT INTO emails` | Notifications' | Fine. But `emails` sits in the same schema as `reservations`, so anyone can join it. |
| `main.py` (the wiring) | imports `outbox`, `OutboxRelay`, `RedisStreamBroker` | none | Fine. Main only builds the parts and plugs them together. |

Two reaches are real: the outbox writer and the relay sit in Notifications, but they work on the booking's table (`outbox`), while `emails` has no schema boundary of its own.

## What moved

| Piece | From | To | Why |
|---|---|---|---|
| The outbox writer | Notifications (`hotel_booking/notifications/outbox.py`) | Reservations (`hotel_booking/reservations/outbox.py`) | It writes in the booking's transaction (ADR-009). |
| The relay | Notifications (`hotel_booking/notifications/outbox.py`) | Reservations (`hotel_booking/reservations/outbox.py`) | It reads and marks the booking's outbox rows. |
| The broker client | Notifications (`hotel_booking/notifications/broker.py`) | Shared, outside the modules (`hotel_booking/broker.py`) | The relay publishes through it and the email service reads through it. |
| The note | Notifications (inside `outbox.py`) | Notifications' public contract (`hotel_booking/notifications/__init__.py`) | It is what Notifications accepts from the booking. |

## Giving `emails` its own schema

- Created `db/move-emails.sql` (`BEGIN; CREATE SCHEMA notifications; ALTER TABLE emails SET SCHEMA notifications; COMMIT;`).
- Updated `db/init.sql` to create `notifications.emails` in the `notifications` schema.
- Updated `PostgresEmailLog.record` in `hotel_booking/notifications/email_service.py` to `INSERT INTO notifications.emails`.

## The rules the build checks

| Rule | What the test reads | What breaks it |
|---|---|---|
| Only Notifications touches `notifications.emails` | Every source file outside Notifications | A query on `emails` from Reservations, Payments, Rooms or the API |
| Notifications touches only its own schema | Every source file inside Notifications | A query on `reservations`, `outbox` or any other table from Notifications |

Main and the tests are not read. Main only wires the modules together, and a test may look anywhere.

I added `# SELECT 1 FROM notifications.emails` to `hotel_booking/reservations/outbox.py`. The checks failed with `"Only Notifications may touch notifications.emails"` and `hotel_booking/reservations/outbox.py touches notifications.emails`. I deleted the line and they were green again: 51 tests and 3 import-linter contracts.

## Step 5 · What changed on the Modules map

- `Reservations` now holds `booking rules, outbox, relay` and owns `public.reservations` and `public.outbox`.
- `Broker client` (`hotel_booking/broker.py`) sits outside every module as shared transport, with dashed arrows from `Reservations` (`publishes a Note`) and to `Notifications` (`hands it over`).
- `Notifications` exposes `Note` in its contract and writes only to its own `notifications.emails` table, highlighted with a red rule border (`Only Notifications touches notifications.emails`).

## What P17 can now do

Notifications reaches nothing of the booking's, and nothing reaches its table. Taking it out means moving `notifications.emails` to its own database and running the email service as its own program. Nothing else in the app has to change.
