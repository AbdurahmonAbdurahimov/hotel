"""P12c Step 2: Redis Stream broker for outbox notes."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from redis import Redis
from redis.exceptions import ResponseError

from hotel_booking.notifications.outbox import Note

STREAM = "notes"
GROUP = "email"
CONSUMER = "hotel"


@dataclass(frozen=True)
class Delivery:
    """One stream entry handed to the email service."""

    entry_id: str
    note: Note


class RedisStreamBroker:
    """Publishes outbox notes to a Redis Stream and delivers them through a consumer group."""

    def __init__(self, connect: Callable[[], Redis]) -> None:
        self._connect = connect
        self._redis: Redis = connect()

    def ensure_group(self) -> None:
        try:
            self._redis.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    def publish(self, note: Note) -> None:
        self._redis.xadd(
            STREAM,
            {
                "id": str(note.id),
                "event": note.event,
                "reservationId": note.reservation_id,
                "payload": note.payload,
            },
        )

    def read(self) -> list[Delivery]:
        for cursor in ("0", ">"):
            reply = self._redis.xreadgroup(GROUP, CONSUMER, {STREAM: cursor}, count=10)
            if not reply:
                continue
            entries = reply[0][1]
            deliveries: list[Delivery] = []
            for entry_id, fields in entries:
                if not fields:
                    continue
                note = Note(
                    int(fields["id"]),
                    fields["event"],
                    fields["reservationId"],
                    fields["payload"],
                )
                deliveries.append(Delivery(entry_id, note))
            if deliveries:
                return deliveries
        return []

    def acknowledge(self, delivery: Delivery) -> None:
        self._redis.xack(STREAM, GROUP, delivery.entry_id)

    def reconnect(self) -> None:
        try:
            self._redis.close()
        except Exception:
            pass
        self._redis = self._connect()
