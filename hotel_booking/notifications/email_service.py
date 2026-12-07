"""P12c Step 2: idempotent email consumer reading from the Redis stream broker."""
from __future__ import annotations

import threading
from typing import Protocol

from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from hotel_booking.notifications import NotificationSender
from hotel_booking.notifications.broker import Delivery, RedisStreamBroker
from hotel_booking.notifications.outbox import describe, reconnect_quietly


class EmailLog(Protocol):
    def record(self, note_id: int, reservation_id: str) -> bool: ...


def handle(delivery: Delivery, emails: EmailLog, sender: NotificationSender) -> bool:
    """Sends one confirmation email if its note has not been handled before. Returns True if sent."""
    note = delivery.note
    if not emails.record(note.id, note.reservation_id):
        print(f"Note {note.id} again: already handled, no second email.", flush=True)
        return False
    sender.send_confirmation(note.confirmation())
    print(f"Email for {note.reservation_id} sent (note {note.id}).", flush=True)
    return True


class PostgresEmailLog:
    """Records handled note ids in PostgreSQL; the primary key blocks duplicate emails."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record(self, note_id: int, reservation_id: str) -> bool:
        row = self._session.execute(
            text(
                "INSERT INTO emails (note_id, reservation_id) "
                "VALUES (:note, :reservation) "
                "ON CONFLICT (note_id) DO NOTHING "
                "RETURNING note_id"
            ),
            {"note": note_id, "reservation": reservation_id},
        ).first()
        return row is not None


class EmailService:
    """Background daemon that reads notes from the broker and sends each email at most once."""

    def __init__(self, engine: Engine, broker: RedisStreamBroker, sender: NotificationSender) -> None:
        self._engine = engine
        self._broker = broker
        self._sender = sender
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="email-service", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def pass_once(self) -> bool:
        deliveries = self._broker.read()
        if not deliveries:
            return False
        for delivery in deliveries:
            with Session(self._engine) as session, session.begin():
                handle(delivery, PostgresEmailLog(session), self._sender)
            self._broker.acknowledge(delivery)
        return True

    def _run(self) -> None:
        ready = False
        down = False
        while not self._stop.is_set():
            try:
                if not ready:
                    self._broker.ensure_group()
                    ready = True
                handled = self.pass_once()
                if down:
                    print("Email service: reading again.", flush=True)
                    down = False
                if not handled:
                    self._stop.wait(0.2)
            except Exception as error:
                if not down:
                    print(f"Email service: {describe(error)} - trying again every second.", flush=True)
                    down = True
                ready = False
                reconnect_quietly(self._broker)
                self._stop.wait(1.0)
