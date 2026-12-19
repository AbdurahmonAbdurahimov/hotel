# Quality scenarios

## Stakeholders

| Who | What they care about |
|---|---|
| Guest | Finds a free room quickly; never loses a booking |
| Receptionist | Never promises one room twice; can cancel at the desk |
| Hotel manager (domain expert) | Knows the rules; wants deposits and SMS soon |
| Development team | Can change one area without breaking the others |
| Email/SMS and payment providers | Outside systems that can be slow or down |

## S1 · Performance: fast room search

| Part | S1 |
|---|---|
| Source | 200 guests |
| Stimulus | Search free rooms for 12–14 Nov |
| Environment | Within one minute |
| Artifact | Free-room search in BookingService |
| Response | Returns correct free rooms |
| Measure | p95 response ≤ 1 second |
| Checked in | P08 (cache), P23 (load test) |

## S2 · Data integrity: no double bookings

| Part | S2 |
|---|---|
| Source | 100 pairs of guests |
| Stimulus | Book the same room and nights at the same moment |
| Environment | Concurrent booking requests |
| Artifact | BookingService.reserve and ReservationStore |
| Response | Exactly one Confirmed reservation per pair |
| Measure | 0 double bookings |
| Checked in | P09 |

## S3 · Availability: a failed message keeps the booking

| Part | S3 |
|---|---|
| Source | The email provider |
| Stimulus | It stops answering |
| Environment | For 10 minutes, during normal bookings |
| Artifact | BookingService.reserve and the notification sender |
| Response | Every valid booking is still Accepted and saved; the failed message is reported |
| Measure | 0 lost bookings; every failed message is counted |
| Checked in | P04 (R6 test, done) and P10 |

## S4 · Security: guests only see their own bookings

| Part | S4 |
|---|---|
| Source | A guest |
| Stimulus | Tries 100 times to read another guest's reservation |
| Environment | Normal operation |
| Artifact | Reservation lookup endpoint |
| Response | Unauthorized access is denied |
| Measure | 0 reservations shown to the wrong guest |
| Checked in | P21 |

## S5 · Modifiability: adding SMS confirmations

| Part | S5 |
|---|---|
| Source | The hotel manager |
| Stimulus | Requests SMS confirmations |
| Environment | Design-time change |
| Artifact | NotificationSender and notifications module |
| Response | SMS sender added without editing BookingService |
| Measure | At most 2 files change; 0 edits to BookingService |
| Checked in | P04 (SMS sender, done) |

## S6 · Sustainability: lower energy per search

| Part | S6 |
|---|---|
| Source | Repeated room searches |
| Stimulus | 1,000 searches for free rooms |
| Environment | Before and after adding search cache |
| Artifact | Search path and Redis cache |
| Response | Cache serves repeated reads without hitting PostgreSQL |
| Measure | At least 20% fewer watt-hours per 1,000 completed searches |
| Checked in | P08, P24 |

## S7 · Release: email changes ship without touching bookings

| Part | S7 |
|---|---|
| Source | Marketing team |
| Stimulus | Ships a new confirmation email template |
| Environment | Normal operation, once a week |
| Artifact | Notifications |
| Response | The new email ships without restarting or risking the booking API |
| Measure | 0 booking-app restarts per email release; 1 team agrees on the release day |
| Checked in | P13 (design), P17 (service split) |
