# How far behind the replica runs

Measured on my laptop, PostgreSQL 18 in Docker, one replica on the same machine.

| Moment | replay_lag | bytes_behind |
| --- | --- | --- |
| Nothing happening | 2 ms | 0 |
| Straight after inserting 200 000 rows | 3 ms (old) | 32 102 352 |
| One second later | 92 ms | 0 |

Three bursts took 96, 52 and 105 ms until the replica had the last row.

Straight after the burst, `replay_lag` still showed the last quiet measurement:
it is the lag of the last change the replica confirmed, not of the change it is
still applying. I trust `bytes_behind` right after a large write because it
measures the exact log distance (`pg_wal_lsn_diff`) between primary and replica
at that moment.

So a read sent to the replica within about 100 ms of a large write can miss it,
and a read within a millisecond or two of a single booking can too.

## Stopping the replica (Step 5)

- **Experiment 1 (async replication, default):** Stopping the replica (`docker compose stop replica`) did not stop the app — reads fell back to the primary (`Hotel-Read-From: primary`) and new bookings completed in milliseconds (`201 Created`).
- **Experiment 2 (`synchronous_commit = remote_apply`):** Stopping the replica caused `POST /reservations` to hang on `COMMIT` (`SyncRep` wait event) until the client timed out after 10 s; once the replica restarted and caught up, the transaction finished committing on the primary without the client ever receiving the `201` reply.
