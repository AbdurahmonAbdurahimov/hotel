"""The HTTP API: endpoints that turn HTTP requests into BookingSaga and BookingService calls.

It lives outside the four modules and uses only their public contracts. main.py decides
which store, saga, and cache the endpoints use.
"""
from __future__ import annotations

import hashlib
import re
import threading
from datetime import date
from pathlib import Path
from typing import Any, Callable

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.api_reads import READ_FROM_HEADER, ReadFrom, ReadWork, ReadYourWrites
from hotel_booking.api_saga import BookingSaga, Outcome, SagaAnswer
from hotel_booking.notifications import NotificationCounts
from hotel_booking.reservations import (
    BookingService,
    DateRange,
    Guest,
    IdempotencyStore,
    Reservation,
    ReservationStore,
    SpecialRequestEdit,
    SpecialRequestState,
)
from hotel_booking.rooms import Room

# One request's work: unit_of_work(work) gives the handler a BookingService and an IdempotencyStore
# sharing the same transaction in the hotel database.
UnitOfWork = Callable[[Callable[[BookingService, IdempotencyStore], Response]], Response]

FIELDS = ("guestName", "guestEmail", "room", "checkIn", "checkOut")
BODY_DETAIL = "The body must be JSON with guestName, guestEmail, room, checkIn and checkOut."
DATE_DETAIL = "checkIn and checkOut must be dates such as 2026-11-12."
SPECIAL_REQUEST_LIMIT = 200
MAX_COUNTER = 2_147_483_647
EDIT_DETAIL = (
    "The body must be JSON with specialRequest (1-200 characters or null) and "
    "basedOn (object mapping machine names to non-negative whole numbers)."
)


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

    def lock_special_request(self, reservation_id: str) -> SpecialRequestState | None:
        self._stats.add("databaseQueries")
        return self._store.lock_special_request(reservation_id)

    def write_special_request(
        self, reservation_id: str, request_text: str | None, version: dict[str, int]
    ) -> None:
        self._stats.add("databaseQueries")
        self._store.write_special_request(reservation_id, request_text, version)

    def keep_clash(
        self,
        reservation_id: str,
        kept: SpecialRequestState,
        other_text: str | None,
        other_version: dict[str, int],
    ) -> None:
        self._stats.add("databaseQueries")
        self._store.keep_clash(reservation_id, kept, other_text, other_version)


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


def parse_edit(body: Any) -> tuple[str | None, dict[str, int]] | JSONResponse:
    """Validates a PUT /reservations/{id}/special-request JSON payload."""
    if not isinstance(body, dict) or "specialRequest" not in body or "basedOn" not in body:
        return problem(400, "InvalidRequest", EDIT_DETAIL)

    request_text = body["specialRequest"]
    if request_text is not None:
        if not isinstance(request_text, str) or not 1 <= len(request_text) <= SPECIAL_REQUEST_LIMIT:
            return problem(400, "InvalidRequest", EDIT_DETAIL)

    based_on = body["basedOn"]
    if not isinstance(based_on, dict):
        return problem(400, "InvalidRequest", EDIT_DETAIL)

    parsed_version: dict[str, int] = {}
    for machine, counter in based_on.items():
        if not isinstance(machine, str) or not machine:
            return problem(400, "InvalidRequest", EDIT_DETAIL)
        if not isinstance(counter, int) or isinstance(counter, bool) or not 0 <= counter <= MAX_COUNTER:
            return problem(400, "InvalidRequest", EDIT_DETAIL)
        parsed_version[machine] = counter

    return request_text, parsed_version


def edit_to_http(reservation_id: str, edit: SpecialRequestEdit) -> JSONResponse:
    """Turns a SpecialRequestEdit into an HTTP status code and JSON body."""
    if edit.outcome == "Saved":
        return JSONResponse(
            {"id": reservation_id, "specialRequest": edit.text, "version": edit.version},
            200,
        )
    if edit.outcome == "NotFound":
        return problem(404, "NotFound", f"There is no confirmed reservation {reservation_id}.")
    if edit.outcome == "Stale":
        return problem(
            409,
            "VersionStale",
            "A newer edit has already been saved. Read the reservation again and retry.",
        )
    return problem(
        409,
        "EditClash",
        "Another edit happened concurrently. The saved request was kept and the clash was recorded.",
    )


def to_http(answer: SagaAnswer) -> JSONResponse:
    """Turns a BookingSaga answer into an HTTP status code and a JSON body."""
    if answer.key_reused:
        return problem(422, "IdempotencyKeyReused", "This key was used for a different request.")
    if answer.in_progress:
        response = problem(
            409,
            "BookingInProgress",
            "This booking is still being processed. Try again shortly.",
        )
        response.headers["Retry-After"] = "1"
        return response
    if answer.refused == "InvalidDates":
        return problem(400, "InvalidDates", "checkOut must be after checkIn.")
    if answer.refused == "Unavailable":
        return problem(409, "Unavailable", "The room is booked for at least one night of this stay.")
    if answer.outcome == Outcome.BOOKED:
        return JSONResponse(
            {"id": answer.reservation_id, "status": "Confirmed", "notificationFailed": False},
            201,
        )
    if answer.outcome == Outcome.DEPOSIT_DECLINED:
        return problem(402, "DepositDeclined", "The deposit for this stay could not be taken.")
    if answer.outcome == Outcome.ROOM_WITHDRAWN:
        return problem(
            409,
            "RoomWithdrawn",
            "The room was taken out of service before the booking could be confirmed.",
        )
    return problem(
        503,
        "DepositUnconfirmed",
        "The card company did not answer, so the room was not booked.",
    )


def create_app(
    rooms: list[Room],
    unit_of_work: UnitOfWork,
    saga: BookingSaga,
    stats: Stats,
    cache: AvailabilityCache,
    notification_counts: Callable[[], NotificationCounts] | None = None,
    reads: ReadWork | None = None,
    own_writes: ReadYourWrites | None = None,
) -> FastAPI:
    # docs/openapi.yaml is the contract, so FastAPI must not publish one of its own.
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    if frontend_dir.is_dir():
        app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

        @app.get("/")
        def index() -> Response:
            return FileResponse(frontend_dir / "index.html")

    @app.exception_handler(RequestValidationError)
    def not_json(request: Request, error) -> JSONResponse:
        detail = EDIT_DETAIL if request.url.path.endswith("/special-request") else BODY_DETAIL
        return problem(400, "InvalidRequest", detail)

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
                free_holder: list[Room] = []

                def load_free(service: BookingService, _keys: IdempotencyStore) -> Response:
                    free_holder.extend(service.find_free_rooms(stay))
                    return Response(status_code=200)

                unit_of_work(load_free)
                free = free_holder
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
        request: Request,
        body: Any = Body(None),
    ) -> Response:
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
        # P11: no Idempotency-Key header means P10 behaviour; an empty header is still a key.
        idempotency_key = request.headers.get("Idempotency-Key")
        request_hash = hash_request(*(body[field] for field in FIELDS))

        answer = to_http(saga.book(guest, room, stay, idempotency_key, request_hash))
        if answer.status_code == 201 and own_writes is not None:
            own_writes.remember(answer)
        return answer

    @app.get("/reservations/{reservation_id}")
    def get_reservation(reservation_id: str, request: Request) -> JSONResponse:
        if reads is not None and own_writes is not None:
            read_answer = reads(own_writes.choose(request), lambda service: service.find_reservation(reservation_id))
            reservation = read_answer.result
            read_from = read_answer.read_from
        else:
            found_holder: list[Reservation | None] = [None]

            def load_one(service: BookingService, _keys: IdempotencyStore) -> Response:
                found_holder[0] = service.find_reservation(reservation_id)
                return Response(status_code=200)

            unit_of_work(load_one)
            reservation = found_holder[0]
            read_from = ReadFrom.PRIMARY

        if reservation is None:
            response = problem(404, "NotFound", f"There is no reservation {reservation_id}.")
        else:
            response = JSONResponse(
                {
                    "id": reservation.id,
                    "room": reservation.room.number,
                    "checkIn": reservation.stay.check_in.isoformat(),
                    "checkOut": reservation.stay.check_out.isoformat(),
                    "status": reservation.status.value,
                    "specialRequest": reservation.special_request,
                    "version": reservation.version,
                }
            )
        response.headers[READ_FROM_HEADER] = read_from.value
        return response

    @app.put("/reservations/{reservation_id}/special-request")
    def edit_special_request(
        reservation_id: str,
        body: Any = Body(None),
    ) -> Response:
        parsed = parse_edit(body)
        if isinstance(parsed, JSONResponse):
            return parsed
        request_text, based_on = parsed

        def do_edit(service: BookingService, _keys: IdempotencyStore) -> Response:
            return edit_to_http(
                reservation_id,
                service.edit_special_request(reservation_id, request_text, based_on),
            )

        answer = unit_of_work(do_edit)
        if answer.status_code == 200 and own_writes is not None:
            own_writes.remember(answer)
        return answer

    @app.delete("/reservations/{reservation_id}")
    def cancel(reservation_id: str) -> Response:
        def do_cancel(service: BookingService, _keys: IdempotencyStore) -> Response:
            if not service.cancel(reservation_id):
                return problem(404, "NotFound", f"There is no confirmed reservation {reservation_id}.")
            return Response(status_code=204)

        answer = unit_of_work(do_cancel)
        if answer.status_code == 204:
            cache.invalidate()  # after the unit of work: the cancel is saved in PostgreSQL
            if own_writes is not None:
                own_writes.remember(answer)
        return answer

    return app
