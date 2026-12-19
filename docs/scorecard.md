# Scorecard: what to take out of the hotel app

Plan for next month (an assumption): 4 email changes, 1 booking-rule change.

| Scenario | Stay one app | Take Payments out | Take Notifications out |
|---|---|---|---|
| S1 · Performance | `0` Search reads cache/replica; untouched. | `0` Search touches neither payments nor emails. | `0` Search touches neither payments nor emails. |
| S2 · Data integrity | `0` Exclusion constraint and saga stay in `db`. | `0` The exclusion constraint stays in the hotel database. | `0` Exclusion constraint and outbox stay in `db`. |
| S3 · Availability | `−` A crash in email code stops the same process as bookings. | `−` A booking would wait on one more program: the payments service, then the card company. | `+` Email crashes or restarts never touch bookings; outbox buffers notes while Notifications is down. |
| S4 · Security | `0` One internal boundary, no extra network hop. | `−` One more program on the network to protect — and it handles money. | `−` One more program and database to secure, though it holds only email delivery state. |
| S5 · Modifiability | `0` Internal module walls exist, but releases are coupled. | `0` SMS confirmations do not touch payments. | `+` Marketing can add SMS or change templates inside Notifications alone. |
| S6 · Sustainability | `+` Single process and single hotel database; lowest idle footprint. | `−` One more program running all day for one call per booking. | `−` One more program and one more database running all day. |
| S7 · Release | `−` 5 booking-app restarts/month; marketing and booking teams must coordinate weekly. | `−` Email changes still restart the booking app: Payments is not what changes weekly. | `+` 1 booking-app restart/month; marketing ships weekly on its own schedule. |

| Cost (counted from the plan) | Stay one app | Take Payments out | Take Notifications out |
|---|---|---|---|
| Restarts of the booking app a month | 5 | 5 | 1 |
| Programs to start, update and watch | 1 | 2 | 2 |
| Hotel databases to run and back up | 1 | 1 or 2 | 2 |
| Programs a booking waits on | 2: hotel database, card company | 3: + the payments service | 2: unchanged |
| New contracts between the hotel's own programs, each with its own tests | 0 | 1: charge and refund | 1: the note (`BookingConfirmed`) |

Winner: **Take Notifications out** — it wins on **S3 (Availability)**, **S5 (Modifiability)**, and **S7 (Release)**, cutting booking-app restarts from 5 to 1 per month without adding any service to the synchronous booking path.
