"""P14 Step 2: transactional outbox and its background relay (owned by Reservations)."""
from __future__ import annotations

import json
import threading
from typing import Callable, Protocol

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from hotel_booking.broker import describe, reconnect_quietly
from hotel_booking.notifications import Confirmation, Note

CONFIRMED_EVENT = "BookingConfirmed"


class OutboxNotificationSender:
    """Writes a BookingConfirmed note into the outbox table, inside the booking's transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def send_confirmation(self, confirmation: Confirmation) -> None:
        payload = json.dumps(
            {
                "reservationId": confirmation.reservation_id,
                "guestEmail": confirmation.guest_email,
                "room": confirmation.room_number,
                "checkIn": confirmation.check_in.isoformat(),
                "checkOut": confirmation.check_out.isoformat(),
            }
        )
        self._session.execute(
            text(
                "INSERT INTO outbox (event, reservation_id, payload) "
                "VALUES (:event, :reservation_id, CAST(:payload AS jsonb))"
            ),
            {
                "event": CONFIRMED_EVENT,
                "reservation_id": confirmation.reservation_id,
                "payload": payload,
            },
        )


class Outbox(Protocol):
    def lock_next_unsent(self) -> Note | None: ...
    def mark_sent(self, note_id: int) -> None: ...


class Publisher(Protocol):
    def publish(self, note: Note) -> None: ...
    def reconnect(self) -> None: ...


def relay_one(
    outbox: Outbox,
    broker: Publisher,
    before_mark: Callable[[int], None] = lambda _id: None,
) -> bool:
    """Locks one unsent note, publishes it to the broker, and marks it sent. Returns True if one was sent."""
    note = outbox.lock_next_unsent()
    if note is None:
        return False
    broker.publish(note)
    before_mark(note.id)
    outbox.mark_sent(note.id)
    return True


class PostgresOutbox:
    """Reads and marks outbox rows on a single PostgreSQL session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_next_unsent(self) -> Note | None:
        row = self._session.execute(
            text(
                "SELECT id, event, reservation_id, payload::text AS payload "
                "FROM outbox "
                "WHERE NOT sent "
                "ORDER BY id "
                "LIMIT 1 "
                "FOR UPDATE SKIP LOCKED"
            )
        ).first()
        if row is None:
            return None
        return Note(int(row.id), row.event, row.reservation_id, row.payload)

    def mark_sent(self, note_id: int) -> None:
        self._session.execute(text("UPDATE outbox SET sent = true WHERE id = :id"), {"id": note_id})


class OutboxRelay:
    """Background daemon that moves unsent outbox rows to the Redis stream broker."""

    def __init__(
        self,
        engine: Engine,
        broker: Publisher,
        before_mark: Callable[[int], None] = lambda _id: None,
    ) -> None:
        self._engine = engine
        self._broker = broker
        self._before_mark = before_mark
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="outbox-relay", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def pass_once(self) -> bool:
        with Session(self._engine) as session, session.begin():
            return relay_one(PostgresOutbox(session), self._broker, self._before_mark)

    def _run(self) -> None:
        down = False
        while not self._stop.is_set():
            try:
                published = self.pass_once()
                if down:
                    print("Relay: publishing again.", flush=True)
                    down = False
                if not published:
                    self._stop.wait(0.2)
            except Exception as error:
                if not down:
                    print(f"Relay: {describe(error)} - trying again every second.", flush=True)
                    down = True
                reconnect_quietly(self._broker)
                self._stop.wait(1.0)
