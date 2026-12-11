# What two-phase commit costs

Measured with `tools/commit_cost.py` (Step 4; the tool was removed with two-phase commit in P12c and is in commit `4b75ac0`): the same job - one row in each database - 200 times
each way, after 20 to warm up, both databases in Docker Desktop on one laptop.

| Run | One after the other (median) | Two-phase commit (median) | Two-phase adds |
|-----|------------------------------|---------------------------|----------------|
| 1   | 0.8 ms (p95: 1.1 ms)         | 1.4 ms (p95: 2.1 ms)      | 0.6 ms         |
| 2   | 0.8 ms (p95: 1.1 ms)         | 1.4 ms (p95: 2.1 ms)      | 0.6 ms         |
| 3   | 0.8 ms (p95: 1.0 ms)         | 1.4 ms (p95: 1.8 ms)      | 0.6 ms         |

Why it costs significantly more: one after the other writes to disk twice (two commits). Two-phase
commit writes five times - two `PREPARE TRANSACTION`s, the decision row, and two `COMMIT PREPARED`s -
and each waits for its own durable write.

What the number does not show: for the whole 1.4 ms the room and the guest's money are locked, not
just for a moment at the end. With the two databases in different cities, every one of those writes
would also wait for a network round trip.
