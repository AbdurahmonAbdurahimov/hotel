# Hotel contexts

## Words

| Word | Meaning here | Code name |
|---|---|---|
| Room | A physical hotel room with a number such as R7 | `Room.number` |
| Room type | Category of room (Standard or Deluxe) | `Room.type` |
| Nightly price | Price for one night in a room | not in code yet |
| Out of service | Room is temporarily unavailable for sale | not in code yet |
| Guest | Person staying at the hotel (name and email) | `Guest` |
| Stay | Check-in to check-out, half-open: 12–14 Nov = nights of 12th and 13th | `DateRange` |
| Reservation | Guest + room number + stay + status, with an id such as R101 | `Reservation` |
| Confirmed | The room is promised to this guest for these nights | `ReservationStatus.CONFIRMED` |
| Cancelled | The promise is withdrawn; the nights are free again | `ReservationStatus.CANCELLED` |
| Book | Create a reservation for a guest, room, and stay | `BookingService.reserve` |
| Cancel | Withdraw a reservation by its id | `BookingService.cancel` |
| Free rooms | Rooms with no Confirmed overlapping reservation for a stay | `BookingService.find_free_rooms` |
| Deposit | Upfront partial payment (30% of stay price) | not in code yet |
| Paid | Deposit payment succeeded | not in code yet |
| Declined | Deposit payment was rejected | not in code yet |
| Confirmation message | Email or SMS sent to confirm a booking | `NotificationSender.send_confirmation` |
| Sent | Message delivered to the notification provider | `EmailNotificationSender.sent` |
| Failed | Message delivery failed | `BookingResult.notification_failed` |

## Rooms

Job: knows which rooms the hotel sells.

| Word | Meaning here |
|---|---|
| Room | A physical hotel room with a number such as R7 |
| Room type | Category of room (Standard or Deluxe) |
| Nightly price | Price for one night in a room |
| Out of service | Room is temporarily unavailable for sale |

Rules this context owns:
- A room that is out of service is not offered to guests.
- The nightly price depends on the room type (Deluxe costs more than Standard).

Needs from other contexts: none.
Tells other contexts: list of available rooms and room details (to Reservations, Payments).

## Reservations

Job: decides whether a guest gets a room for some nights, and keeps every reservation.

| Word | Meaning here |
|---|---|
| Guest | Person staying at the hotel (name and email) |
| Stay | Check-in to check-out, half-open: 12–14 Nov = the nights of the 12th and 13th |
| Reservation | Guest + room number + stay + status, with an id such as R101 |
| Confirmed | The room is promised to this guest for these nights |
| Cancelled | The promise is withdrawn; the nights are free again |
| Book | Create a reservation for a guest, room, and stay |
| Cancel | Withdraw a reservation by its id |
| Free rooms | Rooms with no Confirmed overlapping reservation for a stay |

Rules this context owns:
- A room never has two Confirmed reservations that share a night.
- Check-out must be after check-in.
- Cancelling a reservation frees its nights for new bookings.

Needs from other contexts: the list of rooms (Rooms).
Tells other contexts: ReservationConfirmed (Notifications), DepositRequested (Payments).

## Payments

Job: takes deposits and records whether they were paid.

| Word | Meaning here |
|---|---|
| Deposit | Upfront partial payment (30% of stay price) |
| Paid | Deposit payment succeeded |
| Declined | Deposit payment was rejected |

Rules this context owns:
- The deposit is 30% of the stay's price.
- Only a Paid deposit can be refunded.

Needs from other contexts: nightly price (Rooms), reservation details (Reservations).
Tells other contexts: DepositPaid / DepositDeclined (Reservations).

## Notifications

Job: tells guests what happened, by email or SMS.

| Word | Meaning here |
|---|---|
| Confirmation message | Email or SMS sent to confirm a booking |
| Sent | Message delivered to the notification provider |
| Failed | Message delivery failed |

Rules this context owns:
- A failed message is recorded as Failed and never changes the reservation.

Needs from other contexts: ReservationConfirmed event (Reservations).
Tells other contexts: delivery outcome (logged/reported).

## Same word, different meaning

| Word | Meaning in Reservations | Meaning in other contexts |
|---|---|---|
| Room | A room number (`R7`) used to check overlaps | Rooms: full room catalog with type, price, and out-of-service flag |
| Status | `Confirmed` or `Cancelled` (reservation lifecycle) | Payments: `Paid`/`Declined`; Notifications: `Sent`/`Failed` |
| Cancel | Withdraw a reservation so its nights are free again | Payments: refund a `Paid` deposit |

Sharing one status enum across contexts would couple reservation, payment, and notification lifecycles together so changing one would break the others.

## Rule owners

| Card | Rule | Owner | Why this owner |
|---|---|---|---|
| 1 | A room never has two Confirmed reservations that share a night. | Reservations | It keeps every reservation of the room, so it can check them all together. |
| 2 | Check-out must be after check-in. | Reservations | The stay is its word, and it refuses invalid dates before anything else. |
| 3 | Cancelling a reservation frees its nights for new bookings. | Reservations | Only Confirmed reservations block; Cancelled ones do not. |
| 4 | A room that is out of service is not offered to guests. | Rooms | It knows which rooms are on sale. |
| 5 | The nightly price depends on the room type (Deluxe costs more than Standard). | Rooms | It keeps each room's type and price. |
| 6 | The deposit is 30% of the stay's price. | Payments | Money rules belong to Payments; it asks Rooms for the nightly price. |
| 7 | Only a Paid deposit can be refunded. | Payments | It keeps the payment status. |
| 8 | A failed message is recorded as Failed and never changes the reservation. | Notifications | It keeps the message status (rule R6). |

## Between contexts

### Reservations → Rooms: RoomCatalog (query)
- Request: list available rooms / check room existence (`room_number`).
- Response: `Room(number, type)`.

### Reservations → Notifications: ReservationConfirmed (event)
- Fields: `reservation_id`, `guest_name`, `guest_email`, `room_number`, `check_in`, `check_out`.

### Reservations → Payments: DepositRequested (command/event)
- Fields: `reservation_id`, `guest_name`, `room_number`, `check_in`, `check_out`, `amount`.
