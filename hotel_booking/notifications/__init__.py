"""Notifications: telling guests what happened. Public contract: Confirmation, Note, NotificationCounts, NotificationSender."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class Confirmation:
    """Notifications' own message: it no longer needs the Reservation class."""

    reservation_id: str
    guest_email: str
    room_number: str
    check_in: date
    check_out: date


@dataclass(frozen=True)
class Note:
    """One row from the outbox table, carried to the broker and on to the email service."""

    id: int
    event: str
    reservation_id: str
    payload: str

    def confirmation(self) -> Confirmation:
        data = json.loads(self.payload)
        return Confirmation(
            data["reservationId"],
            data["guestEmail"],
            data["room"],
            date.fromisoformat(data["checkIn"]),
            date.fromisoformat(data["checkOut"]),
        )


@dataclass(frozen=True)
class NotificationCounts:
    accepted: int
    rejected: int
    completed: int
    queued: int


class NotificationSender(Protocol):
    def send_confirmation(self, confirmation: Confirmation) -> None: ...


__all__ = ["Confirmation", "Note", "NotificationCounts", "NotificationSender"]
