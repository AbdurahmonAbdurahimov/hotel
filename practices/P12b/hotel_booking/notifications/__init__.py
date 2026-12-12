"""Notifications: telling guests what happened. Public contract: Confirmation, NotificationCounts, NotificationSender."""
from __future__ import annotations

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
class NotificationCounts:
    accepted: int
    rejected: int
    completed: int
    queued: int


class NotificationSender(Protocol):
    def send_confirmation(self, confirmation: Confirmation) -> None: ...


__all__ = ["Confirmation", "NotificationCounts", "NotificationSender"]
