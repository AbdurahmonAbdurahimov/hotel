"""P12: read your own writes. After a guest books or cancels, her reads go to the primary for a few
seconds, because the replica may not have her change yet. Everyone else keeps reading the replica.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable

from fastapi import Request
from fastapi.responses import Response

from hotel_booking.reservations import BookingService

COOKIE_NAME = "hotel-wrote-at"
READ_FROM_HEADER = "Hotel-Read-From"

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_ONE_MS = timedelta(milliseconds=1)
_LATEST_MS = (datetime.max.replace(tzinfo=timezone.utc) - _EPOCH) // _ONE_MS
_WHOLE_MS = re.compile(f"[0-9]{{1,{len(str(_LATEST_MS))}}}")


class ReadFrom(Enum):
    REPLICA = "replica"
    PRIMARY = "primary"


@dataclass(frozen=True)
class ReadAnswer:
    result: object
    read_from: ReadFrom


ReadWork = Callable[[ReadFrom, Callable[[BookingService], object]], ReadAnswer]


class ReadYourWrites:
    """Decides where a guest's read goes, from the cookie her last write left behind."""

    def __init__(self, now: Callable[[], datetime], window: timedelta) -> None:
        self._now = now
        self.window = window

    def remember(self, response: Response) -> None:
        """Called after a booking or a cancel has been saved on the primary."""
        wrote_at_ms = (self._now() - _EPOCH) // _ONE_MS
        response.set_cookie(
            COOKIE_NAME,
            str(wrote_at_ms),
            max_age=self.window // timedelta(seconds=1),
            path="/",
            samesite="lax",
            httponly=True,
        )

    def choose(self, request: Request) -> ReadFrom:
        """The primary while her note is younger than the window, the replica otherwise."""
        text = request.cookies.get(COOKIE_NAME)
        if text is None or not _WHOLE_MS.fullmatch(text) or int(text) > _LATEST_MS:
            return ReadFrom.REPLICA

        age = self._now() - (_EPOCH + timedelta(milliseconds=int(text)))
        return ReadFrom.PRIMARY if age < self.window else ReadFrom.REPLICA
