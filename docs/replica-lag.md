# Replica lag measurements

- Normal idle lag: ~2 ms.
- Burst lag (200,000 rows): up to ~100 ms.
- `ReadYourWrites` window: 5 seconds (`50x` worst measured lag).
- With `pg_wal_replay_pause()` on the replica:
  - Guest with `hotel-wrote-at` cookie reads from `primary` (`200 OK`, `Hotel-Read-From: primary`).
  - Other guests without the cookie read from `replica` (`404 NotFound`, `Hotel-Read-From: replica`).
  - After 5 seconds, the guest's reads return to `replica`.
