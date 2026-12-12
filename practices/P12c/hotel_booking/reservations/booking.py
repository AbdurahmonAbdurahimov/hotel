from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from hotel_booking.notifications import Confirmation, NotificationSender
from hotel_booking.reservations.domain import DateRange, Guest, Reservation, ReservationStatus
from hotel_booking.reservations.versions import Comparison, advance, compare
from hotel_booking.rooms import FrontDesk, Room

# What a booking takes from the guest's card, per night, in euros.
DEPOSIT_PER_NIGHT = Decimal(120)


class OverlapRejected(Exception):
    """Raised by a ReservationStore when saving an overlapping Pending or Confirmed reservation."""


@dataclass(frozen=True)
class SpecialRequestState:
    status: ReservationStatus
    text: str | None
    version: dict[str, int]


@dataclass(frozen=True)
class SpecialRequestEdit:
    outcome: str
    text: str | None = None
    version: dict[str, int] | None = None


class ReservationStore(Protocol):
    """What BookingService needs from storage. Today a list in memory; in production PostgreSQL."""

    def count(self) -> int: ...
    def has_overlap(self, room: Room, stay: DateRange) -> bool: ...
    def next_reservation_id(self) -> str: ...
    def save(self, reservation: Reservation) -> None: ...
    def find(self, reservation_id: str) -> Reservation | None: ...
    def count_confirmed(self, room: Room, stay: DateRange) -> int: ...
    def lock_special_request(self, reservation_id: str) -> SpecialRequestState | None: ...
    def write_special_request(
        self, reservation_id: str, request_text: str | None, version: dict[str, int]
    ) -> None: ...
    def keep_clash(
        self,
        reservation_id: str,
        kept: SpecialRequestState,
        other_text: str | None,
        other_version: dict[str, int],
    ) -> None: ...


@dataclass(frozen=True)
class BookingResult:
    outcome: str
    reservation_id: str | None = None

    def __str__(self) -> str:
        return self.outcome if self.reservation_id is None else f"{self.outcome} {self.reservation_id}"


class BookingService:
    """Owns the booking rule. Uses only the public contracts of Rooms and Notifications."""

    def __init__(
        self,
        rooms: list[Room],
        store: ReservationStore,
        front_desk: FrontDesk,
        notifications: NotificationSender,
        slow_step_seconds: float = 0,
    ) -> None:
        self.rooms = rooms
        self.store = store
        self.front_desk = front_desk
        self.notifications = notifications
        self.slow_step_seconds = slow_step_seconds

    def find_free_rooms(self, stay: DateRange) -> list[Room]:
        return [
            room
            for room in self.rooms
            if self.front_desk.in_service(room) and not self.store.has_overlap(room, stay)
        ]

    def hold(self, guest: Guest, room: Room, stay: DateRange) -> BookingResult:
        if not stay.is_valid():
            return BookingResult("InvalidDates")
        if not self.front_desk.in_service(room):
            return BookingResult("Unavailable")
        if self.store.has_overlap(room, stay):
            return BookingResult("Unavailable")

        time.sleep(self.slow_step_seconds)  # 0 normally; the race tool makes this step slow

        reservation = Reservation(self.store.next_reservation_id(), guest, room, stay)
        try:
            self.store.save(reservation)
        except OverlapRejected:
            # Another request saved an overlapping reservation after our check and before our save.
            return BookingResult("Unavailable")
        return BookingResult("Held", reservation.id)

    def can_confirm(self, reservation_id: str) -> bool:
        reservation = self.store.find(reservation_id)
        return (
            reservation is not None
            and reservation.status == ReservationStatus.PENDING
            and self.front_desk.in_service(reservation.room)
        )

    def confirm(self, reservation_id: str) -> None:
        reservation = self.store.find(reservation_id)
        if reservation is None or not reservation.confirm():
            raise LookupError(f"Reservation {reservation_id} is not pending.")
        # P12c: no try/except here. Writing the confirmation into the outbox is part of the same
        # transaction as confirming the reservation: both commit together, or both roll back.
        self.notifications.send_confirmation(
            Confirmation(
                reservation.id,
                reservation.guest.email,
                reservation.room.number,
                reservation.stay.check_in,
                reservation.stay.check_out,
            )
        )

    def release(self, reservation_id: str) -> None:
        reservation = self.store.find(reservation_id)
        if reservation is not None:
            reservation.release()

    def cancel(self, reservation_id: str) -> bool:
        reservation = self.store.find(reservation_id)
        return reservation is not None and reservation.cancel()

    def find_reservation(self, reservation_id: str) -> Reservation | None:
        return self.store.find(reservation_id)

    def edit_special_request(
        self, reservation_id: str, request_text: str | None, based_on: dict[str, int]
    ) -> SpecialRequestEdit:
        current = self.store.lock_special_request(reservation_id)
        if current is None or current.status != ReservationStatus.CONFIRMED:
            return SpecialRequestEdit("NotFound")
        relation = compare(based_on, current.version)
        if relation == Comparison.OLDER:
            return SpecialRequestEdit("Stale", current.text, current.version)
        if relation == Comparison.CLASH:
            self.store.keep_clash(reservation_id, current, request_text, based_on)
            return SpecialRequestEdit("Clash", current.text, current.version)
        next_version = advance(based_on, current.version)
        self.store.write_special_request(reservation_id, request_text, next_version)
        return SpecialRequestEdit("Saved", request_text, next_version)
