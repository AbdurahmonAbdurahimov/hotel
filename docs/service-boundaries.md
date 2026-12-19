# Service boundaries

## What runs today

| Store | Runs where | Tables or keys | Written by |
|---|---|---|---|
| Hotel app | one process, port 5080 | nothing of its own | - |
| `db`: hotel database | Docker, port 15432 (container 5432) | `reservations`, `saga_runs`, `idempotency_keys` | the API and the saga |
| | | `outbox` | the saga writes the note; the relay marks it sent |
| | | `emails` | the email service |
| | | `clashes` | the API, when two edits of a special request clash |
| | | `rooms` | `db/init.sql`; the front desk sets `in_service` by hand |
| `replica` | Docker, port 5433 | a copy of `db` | PostgreSQL streaming replication |
| `payments`: the card company | Docker, port 5434 | `accounts`, `charges` | the card company, when the saga asks |
| `cache` | Docker, port 6379 | `availability:v{version}:...`, `availability:version` | the API: answers on a miss, the version on every booking and cancel |
| `broker` | Docker, port 6380 | the stream `notes` | the outbox relay |

Four parts of one program write to the hotel database: the API, the saga, the outbox relay, and the email service.

## One change, three ways

### Change 1: Marketing rewrites the confirmation email (weekly)

| What happens | Monolith | Modular monolith (today) | Microservices |
|---|---|---|---|
| Which code changes | The email code, and anything else that touches it — nothing stops other code from calling it | Only the Notifications module; architecture checks prove nothing else uses its internals | Only the notification service |
| What is released | The whole app | The whole app | The notification service alone |
| What restarts | The API, the saga, the relay, the email loop | The same: they are all one process | The notification service; bookings keep running |
| Who must agree on the day | Everybody | The booking team and marketing | Marketing alone |
| What a mistake can stop | Anything | Anything that brings the process down | Emails, which can wait |

### Change 2: The booking team changes the rule for overlapping stays (monthly)

| What happens | Monolith | Modular monolith (today) | Microservices |
|---|---|---|---|
| Which code changes | The overlap check, and any callers coupled to it | Only the Reservations module | Only the reservations service |
| What is released | The whole app | The whole app | The reservations service |
| What restarts | The API, the saga, the relay, the email loop | The same: they are all one process | The reservations service (bookings still restart) |
| Who must agree on the day | Everybody | The booking team and marketing | The booking team alone |
| What a mistake can stop | Anything | Anything that brings the process down | Bookings (and nothing downstream if events are used) |

Microservices help only the weekly email change, because splitting spares only the parts a change does not touch — the booking API still restarts for any booking-rule change.

## Who owns what

| Capability | Module | Owner | Data it owns | What it needs from others | How it gets it |
|---|---|---|---|---|---|
| Sell each room once | Rooms, Reservations | booking team | `rooms`, `reservations`, `saga_runs`, `idempotency_keys`, `clashes` | the deposit | a call to the card company |
| Take and refund deposits | Payments | booking team | none: the card company owns `accounts` and `charges`; `saga_runs` keeps `charge_request` / `refund_request` | the guest's money | a call |
| Remember an email is owed | outbox and relay | booking team | `outbox` | - | written in the booking's own transaction |
| Tell the guest | Notifications | marketing team | `emails` | guest email, room, dates | an event: the note on the `broker` stream |

On the wrong side of the line: `emails` is the email service's table, currently kept in the booking team's database (`db`).

## Call or event: what a failure on the other side does

| Crossing | Kind | Far side down | The booking | The guest is told |
|---|---|---|---|---|
| booking → email (`broker`) | event | `broker` stopped | Confirmed (`R102`); note waits in `outbox` (`sent = false`) and delivers once `broker` returns | `201 Created` at once; email arrives seconds after `broker` is back |
| booking → card company (`payments`) | call | `payments` stopped | Not booked (`R103` `Cancelled` at once); `saga_runs` stays `compensating` until app restarts and voids `c-R103` | `503 DepositUnconfirmed` after ~6 s of retries |
