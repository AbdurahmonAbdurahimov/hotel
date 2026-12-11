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

## Re-check on 2026-12-11 (current code, after P12c)

The same seven requests were sent with the `docs/requests/*.json` files against PostgreSQL 18 in Docker. The database already held four Cancelled reservations (R101–R104), so the new ids started at R105.

1. `GET /rooms/availability` (12–14 Nov) → `200`, R7 and R8 ✓
2. `POST /reservations` (Maya, R7, 12–14 Nov) → `R105`, `Confirmed` ✓
3. `POST /reservations` (Omar, R7, 13–15 Nov) → `409`, `Unavailable` ✓
4. `POST /reservations` (Omar, R8, 15–15 Nov) → `400`, `InvalidDates` ✓
5. `GET /rooms/availability` (12–14 Nov) → `200`, only R8 ✓
6. `DELETE /reservations/R105` → `204` ✓
7. `DELETE /reservations/R105` → `404`, `NotFound` ✓

Restart check:
1. Booked R7 for Maya → `201`, `R106`.
2. Stopped the app process and started it again.
3. `GET /reservations/R106` → `200`, `Confirmed`, and availability showed only R8 ✓
4. R106 was then cancelled (`204`) to leave the database as it was.
