from __future__ import annotations

import json
import threading
from datetime import date
from typing import Any

from sqlalchemy import exists, func, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from hotel_booking.reservations.booking import OverlapRejected, SpecialRequestState
from hotel_booking.reservations.domain import DateRange, Guest, Reservation, ReservationStatus
from hotel_booking.reservations.idempotency import KeyClaim
from hotel_booking.rooms import Room

UNIQUE_VIOLATION = "23505"
DEADLOCK_DETECTED = "40P01"

# The name of the exclusion constraint in db/init.sql. The store recognises this one violation
# and turns it into OverlapRejected; any other IntegrityError is a real fault and is re-raised.
NO_OVERLAP_CONSTRAINT = "reservations_no_overlap"


class InMemoryReservationStore:
    """Keeps reservations in a list. PostgresReservationStore below has the same methods."""

    def __init__(self) -> None:
        self._rows: list[Reservation] = []
        self.clashes: list[tuple[str, str | None, dict[str, int], str | None, dict[str, int]]] = []
        # save must check and append without another thread fitting in between: this list is the
        # whole database here, so this lock is this store's version of the exclusion constraint.
        self._lock = threading.Lock()

    def count(self) -> int:
        return len(self._rows)

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        return any(row.blocks(room, stay) for row in self._rows)

    def next_reservation_id(self) -> str:
        with self._lock:
            return f"R{101 + len(self._rows)}"

    def save(self, reservation: Reservation) -> None:
        with self._lock:
            if self.has_overlap(reservation.room, reservation.stay):
                raise OverlapRejected(
                    f"{reservation.room.number} already has a reservation holding these nights."
                )
            self._rows.append(reservation)

    def find(self, reservation_id: str) -> Reservation | None:
        return next((row for row in self._rows if row.id == reservation_id), None)

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        return sum(1 for row in self._rows if row.blocks(room, stay))

    def lock_special_request(self, reservation_id: str) -> SpecialRequestState | None:
        row = self.find(reservation_id)
        if row is None:
            return None
        return SpecialRequestState(row.status, row.special_request, dict(row.version))

    def write_special_request(
        self, reservation_id: str, request_text: str | None, version: dict[str, int]
    ) -> None:
        row = self.find(reservation_id)
        if row is not None:
            row.special_request = request_text
            row.version = dict(version)

    def keep_clash(
        self,
        reservation_id: str,
        kept: SpecialRequestState,
        other_text: str | None,
        other_version: dict[str, int],
    ) -> None:
        with self._lock:
            if any(
                c[0] == reservation_id and c[3] == other_text and c[4] == other_version
                for c in self.clashes
            ):
                return
            self.clashes.append(
                (reservation_id, kept.text, dict(kept.version), other_text, dict(other_version))
            )


class ReservationsTables(DeclarativeBase):
    """The tables the Reservations module owns."""


class ReservationRow(ReservationsTables):
    """One row of the reservations table in db/init.sql."""

    __tablename__ = "reservations"
    id: Mapped[str] = mapped_column(primary_key=True)
    guest_name: Mapped[str]
    guest_email: Mapped[str]
    room: Mapped[str]
    check_in: Mapped[date]
    check_out: Mapped[date]
    status: Mapped[str]
    special_request: Mapped[str | None] = mapped_column(default=None)
    version: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class PostgresReservationStore:
    """Keeps reservations in PostgreSQL. main.py creates one per request (a unit of work): it
    remembers the reservations it hands out, and save_changes writes their changes and commits."""

    def __init__(self, session: Session, rooms: list[Room]) -> None:
        self._session = session
        self._rooms = {room.number: room for room in rooms}
        self._loaded: list[tuple[ReservationRow, Reservation]] = []

    def count(self) -> int:
        return self._session.scalar(select(func.count()).select_from(ReservationRow))

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        return self._session.scalar(select(exists(self._holding(room, stay))))

    def next_reservation_id(self) -> str:
        # nextval never hands the same number to two callers, and it does not wait for, or roll
        # back with, the transaction that asked for it. That is exactly what an id needs.
        seq = self._session.scalar(text("SELECT nextval('reservation_ids')"))
        return f"R{seq}"

    def save(self, reservation: Reservation) -> None:
        for attempt in range(2):
            row = ReservationRow(
                id=reservation.id,
                guest_name=reservation.guest.name,
                guest_email=reservation.guest.email,
                room=reservation.room.number,
                check_in=reservation.stay.check_in,
                check_out=reservation.stay.check_out,
                status=reservation.status.value,
                special_request=reservation.special_request,
                version=dict(reservation.version),
            )
            try:
                # A SAVEPOINT, so a refused INSERT rolls back only this statement. Without it the whole
                # request's transaction would be poisoned and save_changes could not commit.
                with self._session.begin_nested():
                    self._session.add(row)
                    self._session.flush()  # INSERT now: the constraint answers here, not at commit
                return
            except OperationalError as error:
                # GiST index page splits under concurrent inserts can occasionally deadlock; retry once.
                if attempt == 0 and getattr(error.orig, "sqlstate", None) == DEADLOCK_DETECTED:
                    continue
                raise
            except IntegrityError as error:
                if NO_OVERLAP_CONSTRAINT in str(error.orig):
                    raise OverlapRejected(
                        f"{reservation.room.number} already has a reservation holding these nights."
                    ) from error
                raise  # a duplicate id, or anything else: a real fault, not a double booking

    def find(self, reservation_id: str) -> Reservation | None:
        row = self._session.get(ReservationRow, reservation_id)
        if row is None:
            return None
        version = row.version if isinstance(row.version, dict) else json.loads(row.version or "{}")
        reservation = Reservation(
            row.id,
            Guest(row.guest_name, row.guest_email),
            self._rooms[row.room],
            DateRange(row.check_in, row.check_out),
            status=ReservationStatus(row.status),
            special_request=row.special_request,
            version=dict(version),
        )
        self._loaded.append((row, reservation))
        return reservation

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        return self._session.scalar(select(func.count()).select_from(self._holding(room, stay).subquery()))

    def lock_special_request(self, reservation_id: str) -> SpecialRequestState | None:
        row = self._session.execute(
            text(
                "SELECT status, special_request, version "
                "FROM reservations "
                "WHERE id = :id "
                "FOR UPDATE"
            ),
            {"id": reservation_id},
        ).first()
        if row is None:
            return None
        version = row.version if isinstance(row.version, dict) else json.loads(row.version or "{}")
        return SpecialRequestState(ReservationStatus(row.status), row.special_request, dict(version))

    def write_special_request(
        self, reservation_id: str, request_text: str | None, version: dict[str, int]
    ) -> None:
        self._session.execute(
            text(
                "UPDATE reservations "
                "SET special_request = :text, version = CAST(:version AS jsonb) "
                "WHERE id = :id"
            ),
            {"id": reservation_id, "text": request_text, "version": json.dumps(version)},
        )

    def keep_clash(
        self,
        reservation_id: str,
        kept: SpecialRequestState,
        other_text: str | None,
        other_version: dict[str, int],
    ) -> None:
        self._session.execute(
            text(
                "INSERT INTO clashes (reservation_id, kept_request, kept_version, other_request, other_version) "
                "VALUES (:id, :kept_text, CAST(:kept_version AS jsonb), :other_text, CAST(:other_version AS jsonb)) "
                "ON CONFLICT (reservation_id, other_version, other_request) DO NOTHING"
            ),
            {
                "id": reservation_id,
                "kept_text": kept.text,
                "kept_version": json.dumps(kept.version),
                "other_text": other_text,
                "other_version": json.dumps(other_version),
            },
        )

    def save_changes(self) -> None:
        """The end of the request: copy each loaded reservation's status to its row; SQLAlchemy writes what changed."""
        for row, reservation in self._loaded:
            row.status = reservation.status.value
        self._session.flush()

    @staticmethod
    def _holding(room: Room, stay: DateRange):
        # Pending or Confirmed reservations of this room that share at least one night with the stay.
        return select(ReservationRow.id).where(
            ReservationRow.room == room.number,
            ReservationRow.status.in_(("Pending", "Confirmed")),
            ReservationRow.check_in < stay.check_out,
            stay.check_in < ReservationRow.check_out,
        )


class InMemoryIdempotencyStore:
    """Thread-safe in-memory idempotency key store for tests."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._rows: dict[str, tuple[str, str | None]] = {}

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        with self._lock:
            existing = self._rows.get(key)
            if existing is not None:
                return KeyClaim(False, existing[0], existing[1])
            self._rows[key] = (request_hash, None)
            return KeyClaim(True)

    def complete(self, key: str, reservation_id: str) -> None:
        with self._lock:
            request_hash, _ = self._rows[key]
            self._rows[key] = (request_hash, reservation_id)

    def release(self, key: str) -> None:
        with self._lock:
            self._rows.pop(key, None)

    def release_for(self, reservation_id: str) -> None:
        with self._lock:
            to_delete = [k for k, (_, rid) in self._rows.items() if rid == reservation_id]
            for key in to_delete:
                self._rows.pop(key, None)


class IdempotencyKeyRow(ReservationsTables):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(primary_key=True)
    request_hash: Mapped[str]
    reservation_id: Mapped[str | None]


class PostgresIdempotencyStore:
    """Keeps idempotency keys in PostgreSQL, on the SAME session as PostgresReservationStore."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def claim(self, key: str, request_hash: str) -> KeyClaim:
        try:
            with self._session.begin_nested():
                self._session.add(IdempotencyKeyRow(key=key, request_hash=request_hash))
                self._session.flush()
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) != UNIQUE_VIOLATION:
                raise
            stored = self._session.execute(
                select(IdempotencyKeyRow.request_hash, IdempotencyKeyRow.reservation_id).where(
                    IdempotencyKeyRow.key == key
                )
            ).one()
            return KeyClaim(False, stored.request_hash, stored.reservation_id)
        return KeyClaim(True)

    def complete(self, key: str, reservation_id: str) -> None:
        row = self._session.get(IdempotencyKeyRow, key)
        if row is not None:
            row.reservation_id = reservation_id
            self._session.flush()

    def release(self, key: str) -> None:
        row = self._session.get(IdempotencyKeyRow, key)
        if row is not None:
            self._session.delete(row)
            self._session.flush()

    def release_for(self, reservation_id: str) -> None:
        self._session.execute(
            text("DELETE FROM idempotency_keys WHERE reservation_id = :id"),
            {"id": reservation_id},
        )
