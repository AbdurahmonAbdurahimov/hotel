# ADR-009: Notifications becomes its own service; everything else stays in one app

## Status
Accepted (P13). Builds on ADR-008.

## Context
- The marketing team plans to change the confirmation email every week (4 releases/month); the booking rules change about once a month (1 release/month). Both are the hotel's plan, not measurements.
- The email service already receives everything it needs from one event on the `broker` Redis Stream (`notes`, P12c). It reads nothing else of the booking's, and writes one table, `emails`, which currently sits in the booking team's database (`db`).
- Today every email change is a release of the whole app: 5 restarts of the booking API a month, 4 of them for emails, and a crash in the email loop brings down the booking API.
- Payments is a synchronous call the booking waits on: with `payments` down, a booking fails with `503 DepositUnconfirmed` (Step 4). Its rules change rarely.

## Decision
Take **Notifications** out of the app as its own program (the notification service) with its own database for `emails`. It keeps reading `BookingConfirmed` notes from `broker`. The `outbox` table and `OutboxRelay` stay with the booking side so notes still commit atomically with the reservation.

**Rooms**, **Reservations**, and **Payments** stay in one modular monolith app.

## Consequences
- **Weekly email releases without restarting bookings:** Booking-app restarts drop from 5/month to 1/month (S7).
- **Isolated failure & modifiability:** An email crash or restart no longer affects bookings (S3), and SMS or new templates can be added inside the notification service alone (S5).
- **Operational cost (worse):** One more program and one more database to run, deploy, back up, monitor, and secure (S4, S6).
- **Explicit event contract:** The `BookingConfirmed` note fields (`reservationId`, `guestEmail`, `room`, `checkIn`, `checkOut`) become a cross-team contract that requires contract tests and backwards-compatible evolution.
- **No cross-table joins:** The notification service cannot join `emails` with `reservations`; anything it needs must travel in the note.

## Rejected
- **Taking Payments out:** Adds a third program to the synchronous booking path (S3 worse) and extra security surface around money (S4 worse) with zero release benefit, since deposit rules change rarely.
- **Every module its own service:** Four programs and four databases for independent releases nobody asked for; checking `rooms.in_service` during booking confirmation would turn a local transaction into a network call.
- **Staying one app:** 4 of every 5 booking-app releases would be for emails, requiring both teams to coordinate every week.

## What would change our mind
- Email changes drop to **≤ 1 per month** (about once a month): the release benefit disappears; stay one app.
- Team size shrinks to **1 developer** running everything: a second program and database cost more to operate than they save.
- Deposit or card-company rules start changing **weekly (≥ 4 times/month)**: re-score taking Payments out.
