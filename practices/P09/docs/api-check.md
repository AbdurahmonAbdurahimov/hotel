# API check: seven requests against PostgreSQL

1. `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` → `200`, R7 and R8 free ✓
2. `POST /reservations` (Maya, R7, 12–14 Nov) → `201`, `R101`, `Confirmed` ✓
3. `POST /reservations` (Omar, R7, 13–15 Nov) → `409`, `Unavailable` ✓
4. `POST /reservations` (Omar, R8, 15–15 Nov) → `400`, `InvalidDates` ✓
5. `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` → `200`, only R8 free ✓
6. `DELETE /reservations/R101` → `204` ✓
7. `DELETE /reservations/R101` → `404`, `NotFound` ✓

## Restart check
- Booked R7 for Maya (`R101`), restarted PostgreSQL/app, queried `GET /rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14` → R7 remains booked (only R8 free) ✓
