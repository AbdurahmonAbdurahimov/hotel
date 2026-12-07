# ADR-008: outbox, sagas, version vectors — and keeping one database where we control the data

## Status

Accepted - P12c. Supersedes ADR-007.

## Context

P12b used two-phase commit (`PREPARE TRANSACTION` / `COMMIT PREPARED`) across the hotel database and the payments database. That worked only because both PostgreSQL instances belonged to us and spoke 2PC, and it still left two major problems:

1. **Systems we do not control do not speak 2PC.** A real card company or email provider will not hold prepared transaction locks while our app decides whether to commit.
2. **Prepared locks block everything on a crash, and RAM queues drop work.** In P12b, crashing between phases left rows locked indefinitely (`blocked_by = {0}`), while crashing after commit dropped confirmation emails held only in RAM (`docs/outbox-trace.md` Step 1).
3. **Independent writers on mutable fields need visible conflicts.** When a guest and the front desk edit a reservation's special request from different devices without seeing each other's latest version, last-write-wins timestamps silently lose edits.

## Decision

Choose the coordination mechanism by whether both sides live in one database we control, or cross a system boundary:

| Job | Boundary | Mechanism | Failure handling |
|---|---|---|---|
| Room hold + idempotency key + saga state | Single database (`hotel`) | Local ACID transaction + `reservations_no_overlap` GiST constraint (`Pending` & `Confirmed`) | All-or-nothing rollback; no cross-DB locks |
| Confirmation email after booking confirms | `hotel` DB -> Redis Stream (`broker`) -> `EmailService` | **Transactional outbox** (`outbox` table written in the confirm transaction) + background `OutboxRelay` + idempotent `emails` log | Broker outage pauses relay without failing bookings; crash before `mark_sent` redelivers at-least-once and `emails.note_id` PK deduplicates to once |
| Room booking + card deposit | `hotel` DB <-> external `CardCompany` (`payments` DB) | **Booking saga** (`saga_runs` state machine: `room_reserved` -> `charged` -> `done`, or `compensating` -> `compensated` / `stuck`) with idempotent `c-<id>` / `r-<id>` requests | Startup `resume_unfinished()` finishes crashes without double-charging; withdrawn room triggers refund; refused refund (closed card) moves to `stuck` in the operator in-tray |
| Concurrent special-request edits | Multiple clients/machines editing `reservations.special_request` | **Version vectors** (`reservations.version`, `compare` / `advance`) + `clashes` table | Older version -> `409 VersionStale`; concurrent incomparable version -> `409 EditClash`, keeps saved request and persists the competing edit in `clashes` |

- Remove two-phase commit (`TwoPhaseCommit`, `decisions` table, `api_commit.py`, `tools/commit_cost.py`).
- Keep all four notification counters on `GET /stats` at `0` for backwards compatibility with earlier clients.
- If the hotel were ever allowed to hold guest balances inside its own database (instead of calling an external card company), the booking and its deposit should move back into a **single local ACID transaction in one database** — never 2PC and never a saga when one database suffices.

## Consequences

- **No blocking window across crashes:** No `pg_prepared_xacts` locks exist. A `Pending` reservation holds the room via the exclusion constraint while the card is charged, and startup recovery resolves unfinished runs automatically.
- **No lost or duplicate emails:** Confirmation notes survive broker outages and process crashes (`docs/outbox-trace.md`), and every note is emailed at most once (`emails` PK).
- **Intermediate states and manual exceptions are explicit:** A guest or operator can observe `Pending` reservations, `Cancelled` reservations after declined/withdrawn bookings, and `stuck` saga runs in the in-tray (`docs/saga-trace.md`) when compensation itself fails (e.g., closed card).
- **Conflicts are visible instead of silently overwritten:** Concurrent special-request edits never overwrite each other silently; `clashes` captures both versions for resolution (`docs/clash-report.md`).
- **Extra moving parts:** Requires a durable stream broker (`redis:8` with `appendonly yes --appendfsync always`), two background threads (`OutboxRelay`, `EmailService`), and operator monitoring of `saga_runs WHERE state NOT IN ('done', 'compensated')` and `clashes`.

## Rejected

- **Keeping two-phase commit (ADR-007):** Impossible against external card companies or mail providers that do not expose `PREPARE TRANSACTION`, and holds indefinite locks on coordinator crashes.
- **In-memory notification queue (P10):** Drops owed confirmations on `kill -9` (`docs/outbox-trace.md` Step 1).
- **Last-write-wins timestamps for special requests:** Vulnerable to clock skew and silently discards concurrent edits from other machines (`docs/clash-report.md`).
