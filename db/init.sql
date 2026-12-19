-- The hotel booking app's tables. PostgreSQL runs this file once, when the database is first created.
-- Rooms owns the rooms table and Reservations owns the reservations table, so there is no foreign key
-- between them: each module keeps its own data (L03).

-- P09 Step 7: the overlap rule, enforced by PostgreSQL itself.
-- btree_gist lets a GiST index hold plain equality (room WITH =) next to a range test
-- (daterange WITH &&). Without it PostgreSQL refuses the constraint: gist has no
-- equality operator class for text on its own.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE rooms (
    number     text    PRIMARY KEY,
    type       text    NOT NULL,
    in_service boolean NOT NULL DEFAULT true
);

CREATE TABLE reservations (
    id              text  PRIMARY KEY,   -- R101, R102 ...: a second R101 is refused
    guest_name      text  NOT NULL,
    guest_email     text  NOT NULL,
    room            text  NOT NULL,
    check_in        date  NOT NULL,
    check_out       date  NOT NULL,
    status          text  NOT NULL CHECK (status IN ('Pending', 'Confirmed', 'Cancelled')),
    special_request text  CHECK (char_length(special_request) BETWEEN 1 AND 200),
    version         jsonb NOT NULL DEFAULT '{}',
    CHECK (check_out > check_in),

    -- P12c: a Pending hold blocks the room just like a Confirmed booking while the card is charged.
    CONSTRAINT reservations_no_overlap EXCLUDE USING gist (
        room WITH =,
        daterange(check_in, check_out, '[)') WITH &&
    ) WHERE (status IN ('Pending', 'Confirmed'))
);

-- P09 Step 1: reservation ids come from here, not from counting the rows.
-- nextval never returns the same number twice, even to two transactions running at the same moment.
CREATE SEQUENCE reservation_ids START 101;

-- P11: idempotency keys, claimed inside the same transaction as the reservation.
CREATE TABLE idempotency_keys (
    key            text PRIMARY KEY,
    request_hash   text NOT NULL,
    reservation_id text,
    created_at     timestamptz NOT NULL DEFAULT now()
);

-- P12c Step 2: transactional outbox. Written inside the same transaction as the Confirmed reservation.
CREATE TABLE outbox (
    id             bigint      GENERATED ALWAYS AS IDENTITY (START WITH 9001) PRIMARY KEY,
    event          text        NOT NULL,
    reservation_id text        NOT NULL,
    payload        jsonb       NOT NULL,
    sent           boolean     NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (reservation_id, event)
);

-- P14 Step 3: Notifications owns its own schema and table, isolated from Reservations' public tables.
CREATE SCHEMA notifications;

-- P12c Step 2: idempotent email log. The primary key stops a second delivery from sending a second email.
CREATE TABLE notifications.emails (
    note_id        bigint      PRIMARY KEY,
    reservation_id text        NOT NULL,
    sent_at        timestamptz NOT NULL DEFAULT now()
);

-- P12c Steps 3-4: saga log. One row per booking across the hotel database and the card company.
CREATE TABLE saga_runs (
    reservation_id text          PRIMARY KEY,
    state          text          NOT NULL CHECK (state IN (
                                     'room_reserved', 'charged', 'done',
                                     'compensating', 'compensated', 'stuck'
                                 )),
    guest_email    text          NOT NULL,
    amount         numeric(10,2) NOT NULL,
    charge_request text          NOT NULL,
    refund_request text,
    outcome        text          CHECK (outcome IN (
                                     'Booked', 'DepositDeclined', 'RoomWithdrawn', 'DepositUnconfirmed'
                                 )),
    note           text,
    updated_at     timestamptz   NOT NULL DEFAULT now()
);

-- P12c Step 5: concurrent special-request edits that could not be ordered by version vectors.
CREATE TABLE clashes (
    id             bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reservation_id text        NOT NULL,
    kept_request   text,
    kept_version   jsonb       NOT NULL,
    other_request  text,
    other_version  jsonb       NOT NULL,
    noticed_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE NULLS NOT DISTINCT (reservation_id, other_version, other_request)
);

INSERT INTO rooms (number, type) VALUES ('R7', 'Standard'), ('R8', 'Deluxe');

-- P12 Step 1: the replica's place in the primary's memory. The primary keeps every change the
-- replica has not received yet, so a replica that was stopped for a while can catch up again.
SELECT pg_create_physical_replication_slot('replica');
