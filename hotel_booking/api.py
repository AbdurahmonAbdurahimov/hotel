"""The HTTP API: endpoints that turn HTTP requests into BookingService calls and back.

It lives outside the four modules and uses only their public contracts. main.py decides
which store and cache the endpoints use, through unit_of_work.
"""
from __future__ import annotations

import hashlib
import re
import threading
from contextlib import AbstractContextManager
from datetime import date
from pathlib import Path
from typing import Any, Callable

from fastapi import Body, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.api_reads import READ_FROM_HEADER, ReadAnswer, ReadFrom, ReadWork, ReadYourWrites
from hotel_booking.notifications import NotificationCounts
from hotel_booking.reservations import (
    BookingResult,
    BookingService,
    DateRange,
    Guest,
    IdempotencyStore,
    Reservation,
    ReservationStore,
)
from hotel_booking.rooms import Room

# One request's work: "with unit_of_work() as (service, keys):" gives the endpoint a BookingService
# and an IdempotencyStore sharing the same transaction.
UnitOfWork = Callable[[], AbstractContextManager[tuple[BookingService, IdempotencyStore]]]

FIELDS = ("guestName", "guestEmail", "room", "checkIn", "checkOut")
BODY_DETAIL = "The body must be JSON with guestName, guestEmail, room, checkIn and checkOut."
DATE_DETAIL = "checkIn and checkOut must be dates such as 2026-11-12."


class Stats:
    """The four counters of GET /stats. FastAPI runs requests on several threads at once,
    so a lock makes every += 1 exact."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts = {"searches": 0, "databaseQueries": 0, "cacheHits": 0, "cacheMisses": 0}

    def add(self, name: str) -> None:
        with self._lock:
            self._counts[name] += 1

    def as_dict(self) -> dict[str, int]:
        with self._lock:
            return dict(self._counts)


class CountingReservationStore:
    """Passes every call on to the real store and counts it: each call is one question to the database."""

    def __init__(self, store: ReservationStore, stats: Stats) -> None:
        self._store = store
        self._stats = stats

    def count(self) -> int:
        self._stats.add("databaseQueries")
        return self._store.count()

    def has_overlap(self, room: Room, stay: DateRange) -> bool:
        self._stats.add("databaseQueries")
        return self._store.has_overlap(room, stay)

    def next_reservation_id(self) -> str:
        self._stats.add("databaseQueries")
        return self._store.next_reservation_id()

    def save(self, reservation: Reservation) -> None:
        self._stats.add("databaseQueries")
        self._store.save(reservation)

    def find(self, reservation_id: str) -> Reservation | None:
        self._stats.add("databaseQueries")
        return self._store.find(reservation_id)

    def count_confirmed(self, room: Room, stay: DateRange) -> int:
        self._stats.add("databaseQueries")
        return self._store.count_confirmed(room, stay)


def problem(status: int, title: str, detail: str) -> JSONResponse:
    """Problem details (RFC 9457): every error has the same three keys."""
    return JSONResponse(
        {"title": title, "status": status, "detail": detail},
        status,
        media_type="application/problem+json",
    )


def hash_request(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()


def parse_date(text: Any) -> date | None:
    """A date written exactly like 2026-11-12, otherwise None."""
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def to_http(result: BookingResult) -> JSONResponse:
    """Turns a booking answer into an HTTP status code and a JSON body (L04)."""
    if result.outcome == "Accepted":
        return JSONResponse(
            {
                "id": result.reservation_id,
                "status": "Confirmed",
                "notificationFailed": result.notification_failed,
            },
            201,
        )
    if result.outcome == "Unavailable":
        return problem(409, "Unavailable", "The room is booked for at least one night of this stay.")
    return problem(400, "InvalidDates", "checkOut must be after checkIn.")


def create_app(
    rooms: list[Room],
    unit_of_work: UnitOfWork,
    stats: Stats,
    cache: AvailabilityCache,
    notification_counts: Callable[[], NotificationCounts] | None = None,
    reads: ReadWork | None = None,
    own_writes: ReadYourWrites | None = None,
) -> FastAPI:
    # docs/openapi.yaml is the contract, so FastAPI must not publish one of its own.
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.exception_handler(RequestValidationError)
    def not_json(request, error) -> JSONResponse:
        return problem(400, "InvalidRequest", BODY_DETAIL)

    @app.get("/openapi.yaml")
    def contract() -> Response:
        return Response(Path("docs/openapi.yaml").read_text(encoding="utf-8"), media_type="application/yaml")

    @app.get("/stats")
    def get_stats() -> JSONResponse:
        data = stats.as_dict()
        if notification_counts is not None:
            counts = notification_counts()
            data.update(
                {
                    "notificationsAccepted": counts.accepted,
                    "notificationsRejected": counts.rejected,
                    "notificationsCompleted": counts.completed,
                    "notificationsQueued": counts.queued,
                }
            )
        return JSONResponse(data)

    @app.get("/rooms/availability")
    def find_free_rooms(
        request: Request, checkIn: str = "", checkOut: str = "", limit: str = "20", after: str = ""
    ) -> JSONResponse:
        check_in, check_out = parse_date(checkIn), parse_date(checkOut)
        if check_in is None or check_out is None:
            return problem(400, "InvalidDates", DATE_DETAIL)
        stay = DateRange(check_in, check_out)
        if not stay.is_valid():
            return problem(400, "InvalidDates", "checkOut must be after checkIn.")
        if not re.fullmatch(r"[0-9]{1,3}", limit) or not 1 <= int(limit) <= 100:
            return problem(400, "InvalidRequest", "limit must be a whole number from 1 to 100.")

        stats.add("searches")
        # Cache-aside (L04): Redis first; only on a miss ask PostgreSQL, then keep a copy.
        key = cache.key(checkIn, checkOut)
        cached = cache.get(key)
        read_from = None
        if cached is not None:
            stats.add("cacheHits")
            numbers = cached.split(",") if cached else []
            free = [room for room in rooms if room.number in numbers]
        else:
            stats.add("cacheMisses")
            if reads is not None and own_writes is not None:
                answer = reads(own_writes.choose(request), lambda service: service.find_free_rooms(stay))
                free = answer.result  # type: ignore[assignment]
                read_from = answer.read_from
            else:
                with unit_of_work() as (service, _):
                    free = service.find_free_rooms(stay)
            cache.set(key, ",".join(sorted(room.number for room in free)))

        # Cursor pagination (L04): the rooms after the last one the client has seen, in text order.
        rest = sorted((room for room in free if room.number > after), key=lambda room: room.number)
        page = rest[: int(limit)]
        response = JSONResponse(
            {
                "checkIn": checkIn,
                "checkOut": checkOut,
                "rooms": [{"number": room.number, "type": room.type} for room in page],
                "next": page[-1].number if len(rest) > len(page) else None,
            }
        )
        if read_from is not None:
            response.headers[READ_FROM_HEADER] = read_from.value
        return response

    @app.post("/reservations")
    def reserve(
        body: Any = Body(None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> JSONResponse:
        if not isinstance(body, dict) or not all(isinstance(body.get(field), str) and body[field] for field in FIELDS):
            return problem(400, "InvalidRequest", BODY_DETAIL)
        check_in, check_out = parse_date(body["checkIn"]), parse_date(body["checkOut"])
        if check_in is None or check_out is None:
            return problem(400, "InvalidDates", DATE_DETAIL)
        room = next((room for room in rooms if room.number == body["room"]), None)
        if room is None:
            return problem(400, "UnknownRoom", f"There is no room {body['room']}.")

        guest = Guest(body["guestName"], body["guestEmail"])
        stay = DateRange(check_in, check_out)
        request_hash = hash_request(*(body[field] for field in FIELDS))

        with unit_of_work() as (service, keys):
            if idempotency_key is None:
                answer = to_http(service.reserve(guest, room, stay))
            else:
                claim = keys.claim(idempotency_key, request_hash)
                if not claim.claimed:
                    if claim.stored_hash != request_hash:
                        return problem(422, "IdempotencyKeyReused", "This key was used for a different request.")
                    return JSONResponse(
                        {"id": claim.stored_reservation_id, "status": "Confirmed", "notificationFailed": False},
                        201,
                    )
                booking = service.reserve(guest, room, stay)
                if booking.outcome == "Accepted" and booking.reservation_id is not None:
                    keys.complete(idempotency_key, booking.reservation_id)
                else:
                    keys.release(idempotency_key)
                answer = to_http(booking)

        if answer.status_code == 201:
            cache.invalidate()  # after the unit of work: the booking is saved in PostgreSQL
            if own_writes is not None:
                own_writes.remember(answer)
        return answer

    @app.get("/reservations/{reservation_id}")
    def get_reservation(reservation_id: str, request: Request) -> JSONResponse:
        if reads is not None and own_writes is not None:
            read_answer = reads(own_writes.choose(request), lambda service: service.find_reservation(reservation_id))
            reservation = read_answer.result
            read_from = read_answer.read_from
        else:
            with unit_of_work() as (service, _):
                reservation = service.find_reservation(reservation_id)
            read_from = ReadFrom.PRIMARY

        if reservation is None:
            response = problem(404, "NotFound", f"There is no reservation {reservation_id}.")
        else:
            response = JSONResponse(
                {
                    "id": reservation.id,
                    "guestName": reservation.guest.name,
                    "room": reservation.room.number,
                    "checkIn": reservation.stay.check_in.isoformat(),
                    "checkOut": reservation.stay.check_out.isoformat(),
                    "status": reservation.status.value,
                }
            )
        response.headers[READ_FROM_HEADER] = read_from.value
        return response

    @app.delete("/reservations/{reservation_id}")
    def cancel(reservation_id: str) -> Response:
        with unit_of_work() as (service, _):
            cancelled = service.cancel(reservation_id)
        if not cancelled:
            return problem(404, "NotFound", f"There is no confirmed reservation {reservation_id}.")
        cache.invalidate()  # after the unit of work: the cancel is saved in PostgreSQL
        response = Response(status_code=204)
        if own_writes is not None:
            own_writes.remember(response)
        return response

    return app
