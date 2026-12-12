# Hotel Booking App

A modular monolith hotel booking API built with Python, FastAPI, SQLAlchemy, PostgreSQL 18 (primary, streaming read replica, and separate card-company `payments` database), and Redis 8 (availability cache + durable stream broker).

## Prerequisites

- **Python 3.12+**
- **Docker** and **Docker Compose** (required for running the full HTTP API with PostgreSQL and Redis; unit tests and in-memory demos run without Docker)

## 1. Setup

Create and activate a virtual environment, then install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` if you want to customize local ports or tuning variables:

```bash
cp .env.example .env
```

## 2. Run Tests & Architecture Checks (No Docker Required)

The 48 unit, API, outbox, saga, version-vector, and architecture border tests run against in-memory stores:

```bash
python3 -m unittest -v
```

Verify module boundaries defined in `pyproject.toml` with `import-linter`:

```bash
lint-imports
```

## 3. Run the In-Memory Demos (No Docker Required)

- **Booking/Search/Cancel demo (via `BookingSaga`):**
  ```bash
  python3 main.py --demo
  ```
- **Concurrency race demo (in-memory):**
  ```bash
  python3 main.py --race
  ```

## 4. Start PostgreSQL (Primary, Replica, Payments) and Redis (Cache, Broker)

Start all five containers in the background:

```bash
docker compose up -d --wait
```

Services started:
- `db`: PostgreSQL 18 primary on `localhost:15432` (database `hotel`, user `hotel`, password `hotel`; set `HOTEL_DB_PORT=15432` in `.env`)
- `replica`: PostgreSQL 18 streaming read replica on `localhost:5433`
- `payments`: PostgreSQL 18 external card-company database on `localhost:5434` (database `payments`, user `hotel`, password `hotel`)
- `cache`: Redis 8 availability cache on `localhost:6379`
- `broker`: Redis 8 durable stream broker (`--appendonly yes --appendfsync always`) on `localhost:6380`

Check container status:

```bash
docker compose ps
```

If you need to reset all volumes so `db/init.sql` and `db/payments.sql` run again from scratch:

```bash
docker compose down -v
docker compose up -d --wait
```

## 5. Run the HTTP API

With Docker services running:

```bash
python3 main.py
```

On startup, the app automatically runs `saga.resume_unfinished()` to finish any saga runs left incomplete by a crash, starts the `OutboxRelay` and idempotent `EmailService` background threads, and listens on `http://localhost:5080` by default.

Open **`http://localhost:5080/`** in your browser to use the minimalist web frontend (`frontend/index.html`, `frontend/styles.css`, `frontend/app.js`) for searching rooms, booking with an `Idempotency-Key`, viewing reservations across the primary/replica read-your-writes window, editing special requests with version vectors, cancelling bookings, and inspecting live `/stats`.

### Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `HOTEL_PORT` | `5080` | Port the HTTP API listens on |
| `HOTEL_DB_PORT` | `5432` | Primary PostgreSQL port (`15432` with the default `docker-compose.yml`) |
| `HOTEL_REPLICA_PORT` | `5433` | Read replica PostgreSQL port |
| `HOTEL_PAYMENTS_PORT` | `5434` | External card-company PostgreSQL port |
| `HOTEL_REDIS_PORT` | `6379` | Redis cache port |
| `HOTEL_BROKER_PORT` | `6380` | Redis stream broker port |
| `HOTEL_EMAIL_SECONDS` | `0` | Simulated delay (seconds) for sending confirmation emails |
| `HOTEL_SLOW_STEP` | `0` | Artificial delay (seconds) between overlap check and hold insert in `BookingService.hold` |
| `HOTEL_READ_YOUR_WRITES_SECONDS` | `5` | Seconds after a write that a client's reads route to the primary |
| `HOTEL_CRASH_BEFORE_MARK` | `0` | Set to `1` to crash `OutboxRelay` after publishing to the broker and before marking `outbox.sent = true` |
| `HOTEL_CRASH_AFTER_CHARGE` | `0` | Set to `1` to crash `BookingSaga` right after `CardCompany.charge` and before `saga_runs` leaves `room_reserved` |

## 6. Try the API with `curl`

Sample request payloads are in `docs/requests/`.

- **Search free rooms:**
  ```bash
  curl -i "http://localhost:5080/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
  ```

- **Book a room (saving the `hotel-wrote-at` cookie and using an `Idempotency-Key`):**
  ```bash
  curl -i -c cookies.txt -X POST http://localhost:5080/reservations \
    -H "Content-Type: application/json" \
    -H "Idempotency-Key: k-7f3a" \
    --data "@docs/requests/maya-r7.json"
  ```

- **View a reservation (includes `specialRequest` and `version`; sending the cookie routes reads to primary for 5 s):**
  ```bash
  curl -i -b cookies.txt http://localhost:5080/reservations/R101
  ```

- **Edit a special request (guarded by a version vector):**
  ```bash
  curl -i -X PUT http://localhost:5080/reservations/R101/special-request \
    -H "Content-Type: application/json" \
    --data "@docs/requests/maya-late-checkout.json"
  ```
  Sending an older `basedOn` vector (`docs/requests/maya-early-check-in.json`) returns `409 VersionStale`; sending an incomparable concurrent vector (`docs/requests/front-desk-extra-bed.json`) returns `409 EditClash`, keeps the saved request, and records the conflict in `clashes`.

- **Cancel a reservation:**
  ```bash
  curl -i -X DELETE http://localhost:5080/reservations/R101
  ```

- **Inspect search cache counters:**
  ```bash
  curl -s http://localhost:5080/stats
  ```

- **Fetch the OpenAPI 3.1.0 specification (`1.6.0`):**
  ```bash
  curl -s http://localhost:5080/openapi.yaml
  ```

## 7. Run the Tools (`tools/`)

With `python3 main.py` running against Docker:

- **Benchmark 1,000 availability searches:**
  ```bash
  python3 tools/measure.py
  python3 tools/measure.py 2026-12-31 2027-01-02
  ```

- **Send a burst of 30 bookings:**
  ```bash
  python3 tools/burst.py
  ```

- **Send two concurrent booking requests for the same room/nights:**
  ```bash
  python3 tools/race_http.py
  # Or against a second instance on port 5081:
  python3 tools/race_http.py http://localhost:5081
  ```

## 8. Documentation

- `docs/openapi.yaml` — OpenAPI 3.1.0 API contract (`1.6.0`)
- `docs/requirements.md` & `docs/quality-scenarios.md` — Functional requirements (`R1`–`R6`) and quality scenarios (`S1`–`S6`)
- `docs/contexts.md` & `docs/diagrams.drawio` — Bounded contexts and architecture diagrams
- `docs/adr-001-modular-monolith.md` through `docs/adr-008-sagas-and-one-database.md` — Architecture Decision Records (`ADR-008` supersedes `ADR-007`)
- `docs/outbox-trace.md`, `docs/saga-trace.md`, `docs/clash-report.md` — P12c live traces for the transactional outbox, booking saga recovery/in-tray, and version-vector clash detection
- `docs/design-notes.md` — Incremental design notes across all stages
- `practices/` — one folder per practice, P01 to P12c: the project as it stood at the end of each lesson, with a README (in Uzbek) on what was done; see `practices/README.md`
- `practices/P01/` — P01 written plan (scope, requirements, glossary, context sketch) and how each promise maps to this hotel project
- `practices/P02/` — P02 OS lab: parent/child process code, real run evidence and `Worksheet.md`
