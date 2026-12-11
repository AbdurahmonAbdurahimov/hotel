# Cache experiment: the free-room search

## Measurements
| Run | Searches | DB queries | Cache hits | Cache misses | Average | p95 |
|---|---:|---:|---:|---:|---:|---:|
| No cache (Step 1) | 1,000 | 2,000 | 0 | 0 | 5.9 ms | 13.1 ms |
| With Redis cache-aside (Step 4) | 1,000 | 2 | 999 | 1 | 1.3 ms | 2.1 ms |

- Both runs meet S1 (p95 ≤ 1 s) by a wide margin. The cache cut p95 from 13.1 ms to 2.1 ms.
- The cache removed 1,998 of the 2,000 database queries; only the first search, the one miss, reached PostgreSQL.

*Average and p95 come from `python tools/measure.py` (1,000 searches, 12–14 Nov), re-measured on 2026-12-11 on my laptop with PostgreSQL 18 and Redis 8 in Docker. The "no cache" run used a cache that never stores anything, so every search went to PostgreSQL. It reported 1,000 misses: the original Step 1 build had no cache, so it counted 0. The query and hit counts match the original runs exactly.*

## Stale result (Step 5, before invalidation)
Before adding `cache.invalidate()`, booking R7 after caching `12–14 Nov` caused subsequent searches within the 30s TTL to still return `R7, R8`, while `POST /reservations` for Omar on `13–15 Nov` still returned `409 Unavailable` from PostgreSQL.

## After invalidation (Step 6)
Raising `availability:version` in `POST /reservations` (on `201 Accepted`) and `DELETE /reservations/{id}` (on `204`) immediately makes older keys unreachable, so the next search returns `R8` after booking and `R7, R8` after cancelling.

## Hot key and the next bottleneck (Step 7)
Under a hot-key burst (e.g. New Year dates) with cache-aside, all 1,000 searches hit Redis (999 hits, 1 miss, 2 DB queries), moving the bottleneck from search reads to concurrent `POST /reservations` writes (addressed in P09).
