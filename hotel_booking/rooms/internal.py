from __future__ import annotations

from sqlalchemy import Engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from hotel_booking.rooms.catalog import Room


class InMemoryRoomCatalog:
    """Keeps the hotel's rooms in a list. Only main.py and the tests create it."""

    def __init__(self, rooms: list[Room]) -> None:
        self._rooms = list(rooms)

    def all(self) -> list[Room]:
        return list(self._rooms)


class InMemoryFrontDesk:
    """Tracks which rooms are out of service in memory. Only main.py and the tests create it."""

    def __init__(self, out_of_service: set[str] | None = None) -> None:
        self.out_of_service: set[str] = set(out_of_service or ())

    def in_service(self, room: Room) -> bool:
        return room.number not in self.out_of_service


class RoomsTables(DeclarativeBase):
    """The tables the Rooms module owns."""


class RoomRow(RoomsTables):
    """One row of the rooms table in db/init.sql."""

    __tablename__ = "rooms"
    number: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str]
    in_service: Mapped[bool] = mapped_column(default=True)


class PostgresRoomCatalog:
    """Reads the hotel's rooms from PostgreSQL. Only main.py creates it."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def all(self) -> list[Room]:
        with Session(self._engine) as session:
            return [Room(row.number, row.type) for row in session.scalars(select(RoomRow))]


class PostgresFrontDesk:
    """Checks rooms.in_service in PostgreSQL on the caller's session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def in_service(self, room: Room) -> bool:
        value = self._session.scalar(
            text("SELECT in_service FROM rooms WHERE number = :room"),
            {"room": room.number},
        )
        return bool(value)
