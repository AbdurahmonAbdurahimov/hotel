# Special-request clash report

## Step 5: three edits against `R101`

Against Maya's confirmed reservation `R101` (initial `specialRequest: null`, `version: {}`), sent three `PUT /reservations/R101/special-request` requests:

| # | Request fixture | Sent `specialRequest` | Sent `basedOn` | Comparison vs stored | HTTP answer | Stored after request |
|---|---|---|---|---|---|---|
| 1 | `docs/requests/maya-late-checkout.json` | `"late checkout"` | `{}` | `same` (`{}` == `{}`) | `200 OK` (`version: {"A": 1}`) | `"late checkout"`, `{"A": 1}` |
| 2 | `docs/requests/maya-early-check-in.json` | `"early check-in"` | `{}` | `older` (`{}` < `{"A": 1}`) | `409 VersionStale` | `"late checkout"`, `{"A": 1}` |
| 3 | `docs/requests/front-desk-extra-bed.json` | `"extra bed"` | `{"B": 1}` | `clash` (`{"B": 1}` incomparable with `{"A": 1}`) | `409 EditClash` | `"late checkout"`, `{"A": 1}` |

### Observed state after all three edits

- `GET /reservations/R101` (served from `replica`):
  ```json
  {"id":"R101","room":"R7","checkIn":"2026-11-12","checkOut":"2026-11-14","status":"Confirmed","specialRequest":"late checkout","version":{"A":1}}
  ```
- `clashes` table in `hotel`:
  ```
   id | reservation_id | kept_request  | kept_version | other_request | other_version
  ----+----------------+---------------+--------------+---------------+---------------
    1 | R101           | late checkout | {"A": 1}     | extra bed     | {"B": 1}
  ```

### Re-check on 2026-12-11

The same three files against a fresh booking, R114, on the current code: `200` with `version {"A":1}`, then `409 VersionStale`, then `409 EditClash`. The `clashes` table kept `late checkout {"A": 1}` and recorded `extra bed {"B": 1}`. The booking's confirmation went through the outbox: note 9006 was marked `sent` and the `emails` table has one row for R114.

## Why version vectors instead of wall-clock timestamps (last-write-wins)

If edits were ordered by wall-clock timestamps ("last write wins"):
- **Silent data loss on concurrent edits:** Edit 3 (`"extra bed"`, made on another machine `B` that had never seen Maya's `"late checkout"`) would have a later clock timestamp and would silently overwrite `"late checkout"`. Nobody would know Maya's request disappeared.
- **Clock skew makes ordering unreliable:** Two machines' clocks can disagree by milliseconds or seconds; an edit that actually happened earlier can carry a larger timestamp and win over a newer edit.
- **Stale retries cannot be separated from concurrent edits:** A wall clock only gives a single number. With a version vector (`{"A": 1}` vs `{}` vs `{"B": 1}`), the server distinguishes **strictly older** (`{}` < `{"A": 1}` -> `409 VersionStale`, simply re-read and retry) from **genuinely concurrent** (`{"B": 1}` vs `{"A": 1}` -> `409 EditClash`, preserve the saved value and record the competing edit in `clashes` so a person or client merge can resolve it without losing either request).
