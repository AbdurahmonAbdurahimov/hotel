"""P14 Step 2: shared Redis Stream broker and helpers for outbox notes and email delivery."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy.exc import OperationalError

from hotel_booking.notifications import Note

STREAM = "notes"
GROUP = "email"
CONSUMER = "hotel"
UNREACHABLE_CLASSES = ("08", "57")


@dataclass(frozen=True)
class Delivery:
    """One stream entry handed to the email service."""

    entry_id: str
    note: Note


def describe(error: Exception) -> str:
    """A short, human-readable one-line reason for a background loop error."""
    if isinstance(error, (RedisConnectionError, RedisTimeoutError)):
        return "the broker did not answer"
    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate is None or str(sqlstate)[:2] in UNREACHABLE_CLASSES:
            return "the hotel database did not answer"
    return " ".join(str(error).split())


def reconnect_quietly(broker: Any) -> None:
    try:
        broker.reconnect()
    except Exception:
        pass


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
