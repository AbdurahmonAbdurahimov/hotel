# Requirements: hotel booking app, version 1

## R1 · Search
A guest or receptionist can list the rooms that are free for given dates.
Check: empty hotel, 12–14 November → R7, R8.
Proof: `Free rooms 12-14 Nov: R7, R8`.

## R2 · Book
A guest or receptionist can book a free room. The app answers with a reservation id.
Check: Maya books R7 for 12–14 November → Accepted R101.
Proof: `Maya books R7 12-14 Nov: Accepted R101`.

## R3 · No clash
A room never has two Confirmed bookings on the same night. Check-out must be after check-in.
Check: Omar asks for R7 on 13–15 → Unavailable. 15–15 → InvalidDates.
Proof: `Omar books R7 13-15 Nov: Unavailable` and `Omar books R8 15-15 Nov: InvalidDates`.

More examples:
- Maya R7 12–14 → Confirmed (nights of 12th and 13th)
- Omar R7 13–15 → Unavailable (night of the 13th)
- Nora R7 14–16 → Accepted (no shared night; check-out day 14th is free)
- Guest A R8 22–24 (while R8 is booked 20–22) → Accepted (no shared night; check-out day 22nd is free)
- Guest B R8 21–23 (while R8 is booked 20–22) → Unavailable (night of the 21st)

## R4 · Cancel
A booking can be cancelled. It is kept as Cancelled and no longer blocks the room.
Check: Maya cancels R101 → R7 is free again for 12–14.
Proof: `Maya cancels R101: True` followed by `Free rooms 12-14 Nov: R7, R8`.

## R5 · View
A booking can be looked up by its id.
Check: R101 → Maya, R7, 12–14 November, Confirmed.
Proof: `ReservationStore.find("R101")` returns Maya's reservation for R7 on 12–14 November.

## R6 · Safe confirmation failure
If sending a confirmation fails after the reservation is saved, the booking stays Confirmed and the app returns `Accepted <id>` with `notification_failed=True`.
Check: FakeNotificationSender fails → `Accepted R101`, `notification_failed=True`, `store.count() == 1`.
Proof: `test_a_failed_confirmation_keeps_the_booking` passes.
