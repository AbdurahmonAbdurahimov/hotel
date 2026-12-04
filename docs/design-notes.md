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
