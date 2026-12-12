# Cache experiment: the free-room search

## Measurements
| Run | Searches | DB queries | Cache hits | Cache misses |
|---|---:|---:|---:|---:|
| Without cache (Step 1) | 1,000 | 2,000 | 0 | 0 |
| With Redis cache-aside (Step 4) | 1,000 | 2 | 999 | 1 |

## Stale result (Step 5, before invalidation)
Before adding `cache.invalidate()`, booking R7 after caching `12–14 Nov` caused subsequent searches within the 30s TTL to still return `R7, R8`, while `POST /reservations` for Omar on `13–15 Nov` still returned `409 Unavailable` from PostgreSQL.

## After invalidation (Step 6)
Raising `availability:version` in `POST /reservations` (on `201 Accepted`) and `DELETE /reservations/{id}` (on `204`) immediately makes older keys unreachable, so the next search returns `R8` after booking and `R7, R8` after cancelling.

## Hot key and the next bottleneck (Step 7)
Under a hot-key burst (e.g. New Year dates) with cache-aside, all 1,000 searches hit Redis (999 hits, 1 miss, 2 DB queries), moving the bottleneck from search reads to concurrent `POST /reservations` writes (addressed in P09).
