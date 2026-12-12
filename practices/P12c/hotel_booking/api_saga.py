"""P12c Steps 3-4: booking saga across the hotel database and the external card company."""
from __future__ import annotations

import threading
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import Enum
from typing import Callable, Protocol, TypeVar

from sqlalchemy import text
from sqlalchemy.orm import Session

from hotel_booking.payments import CardCompany, ChargeStatus, RefundStatus
from hotel_booking.reservations import (
    DEPOSIT_PER_NIGHT,
    BookingService,
    DateRange,
    Guest,
    IdempotencyStore,
)
from hotel_booking.rooms import Room

ROOM_RESERVED = "room_reserved"
CHARGED = "charged"
DONE = "done"
COMPENSATING = "compensating"
COMPENSATED = "compensated"
STUCK = "stuck"
UNFINISHED = (ROOM_RESERVED, CHARGED, COMPENSATING)


class Outcome(Enum):
    BOOKED = "Booked"
    DEPOSIT_DECLINED = "DepositDeclined"
    ROOM_WITHDRAWN = "RoomWithdrawn"
    DEPOSIT_UNCONFIRMED = "DepositUnconfirmed"


@dataclass(frozen=True)
class SagaRun:
    reservation_id: str
    state: str
    guest_email: str
    amount: Decimal
    charge_request: str
    refund_request: str | None = None
    outcome: Outcome | None = None
    note: str | None = None


@dataclass(frozen=True)
class SagaAnswer:
    reservation_id: str | None = None
    outcome: Outcome | None = None
    in_progress: bool = False
    key_reused: bool = False
    refused: str | None = None


class LostRace(Exception):
    """Raised when another caller or recovery already moved the saga run out of the expected state."""


class SagaLog(Protocol):
    def start(self, run: SagaRun) -> None: ...
    def move(self, run: SagaRun, from_state: str) -> bool: ...
    def find(self, reservation_id: str) -> SagaRun | None: ...
    def unfinished(self) -> list[SagaRun]: ...


class InMemorySagaLog:
    """Thread-safe saga log in memory for tests and demos."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._runs: dict[str, SagaRun] = {}

    def start(self, run: SagaRun) -> None:
        with self._lock:
            self._runs[run.reservation_id] = run

    def move(self, run: SagaRun, from_state: str) -> bool:
        with self._lock:
            current = self._runs.get(run.reservation_id)
            if current is None or current.state != from_state:
                return False
            self._runs[run.reservation_id] = run
            return True

    def find(self, reservation_id: str) -> SagaRun | None:
        with self._lock:
            return self._runs.get(reservation_id)

    def unfinished(self) -> list[SagaRun]:
        with self._lock:
            return [run for run in self._runs.values() if run.state in UNFINISHED]


class PostgresSagaLog:
    """Stores saga runs in the hotel database, sharing the hotel step's transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def start(self, run: SagaRun) -> None:
        self._session.execute(
            text(
                "INSERT INTO saga_runs "
                "(reservation_id, state, guest_email, amount, charge_request, refund_request, outcome, note) "
                "VALUES (:id, :state, :guest_email, :amount, :charge_request, :refund_request, :outcome, :note)"
            ),
            {
                "id": run.reservation_id,
                "state": run.state,
                "guest_email": run.guest_email,
                "amount": run.amount,
                "charge_request": run.charge_request,
                "refund_request": run.refund_request,
                "outcome": run.outcome.value if run.outcome is not None else None,
                "note": run.note,
            },
        )

    def move(self, run: SagaRun, from_state: str) -> bool:
        row = self._session.execute(
            text(
                "UPDATE saga_runs "
                "SET state = :state, refund_request = :refund_request, outcome = :outcome, "
                "    note = :note, updated_at = now() "
                "WHERE reservation_id = :id AND state = :from_state "
                "RETURNING reservation_id"
            ),
            {
                "id": run.reservation_id,
                "from_state": from_state,
                "state": run.state,
                "refund_request": run.refund_request,
                "outcome": run.outcome.value if run.outcome is not None else None,
                "note": run.note,
            },
        ).first()
        return row is not None

    def find(self, reservation_id: str) -> SagaRun | None:
        row = self._session.execute(
            text(
                "SELECT reservation_id, state, guest_email, amount, charge_request, "
                "       refund_request, outcome, note "
                "FROM saga_runs "
                "WHERE reservation_id = :id"
            ),
            {"id": reservation_id},
        ).first()
        return _to_run(row) if row is not None else None

    def unfinished(self) -> list[SagaRun]:
        rows = self._session.execute(
            text(
                "SELECT reservation_id, state, guest_email, amount, charge_request, "
                "       refund_request, outcome, note "
                "FROM saga_runs "
                "WHERE state IN ('room_reserved', 'charged', 'compensating') "
                "ORDER BY reservation_id"
            )
        ).all()
        return [_to_run(row) for row in rows]


def _to_run(row) -> SagaRun:
    return SagaRun(
        reservation_id=row.reservation_id,
        state=row.state,
        guest_email=row.guest_email,
        amount=Decimal(row.amount),
        charge_request=row.charge_request,
        refund_request=row.refund_request,
        outcome=Outcome(row.outcome) if row.outcome is not None else None,
        note=row.note,
    )


@dataclass(frozen=True)
class HotelWork:
    service: BookingService
    keys: IdempotencyStore
    runs: SagaLog


T = TypeVar("T")
Hotel = Callable[[Callable[[HotelWork], T]], T]


class BookingSaga:
    """Runs a booking as short local transactions in the hotel DB around an external card call."""

    def __init__(
        self,
        hotel: Hotel,
        card: CardCompany,
        after_charge: Callable[[str], None] = lambda _id: None,
        rooms_changed: Callable[[], None] = lambda: None,
    ) -> None:
        self._hotel = hotel
        self._card = card
        self._after_charge = after_charge
        self._rooms_changed = rooms_changed

    def book(
        self,
        guest: Guest,
        room: Room,
        stay: DateRange,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> SagaAnswer:
        started = self._hold(guest, room, stay, idempotency_key, request_hash)
        if isinstance(started, SagaAnswer):
            return started
        self._rooms_changed()
        return self._answer(self._drive(started))

    def resume_unfinished(self) -> list[tuple[str, str, str]]:
        unfinished = self._hotel(lambda work: work.runs.unfinished())
        summary: list[tuple[str, str, str]] = []
        for run in unfinished:
            found = run.state
            ended = self._drive(run)
            summary.append((run.reservation_id, found, ended.state))
        return summary

    def _hold(
        self,
        guest: Guest,
        room: Room,
        stay: DateRange,
        idempotency_key: str | None,
        request_hash: str | None,
    ) -> SagaRun | SagaAnswer:
        def step(work: HotelWork) -> SagaRun | SagaAnswer:
            if idempotency_key is not None:
                claim = work.keys.claim(idempotency_key, request_hash or "")
                if not claim.claimed:
                    if claim.stored_hash != (request_hash or ""):
                        return SagaAnswer(key_reused=True)
                    if claim.stored_reservation_id is None:
                        return SagaAnswer(in_progress=True)
                    existing = work.runs.find(claim.stored_reservation_id)
                    if existing is None or existing.state in UNFINISHED:
                        return SagaAnswer(in_progress=True)
                    return self._answer(existing)

            held = work.service.hold(guest, room, stay)
            if held.outcome != "Held" or held.reservation_id is None:
                if idempotency_key is not None:
                    work.keys.release(idempotency_key)
                return SagaAnswer(refused=held.outcome)

            run = SagaRun(
                reservation_id=held.reservation_id,
                state=ROOM_RESERVED,
                guest_email=guest.email,
                amount=DEPOSIT_PER_NIGHT * stay.nights(),
                charge_request=f"c-{held.reservation_id}",
            )
            work.runs.start(run)
            if idempotency_key is not None:
                work.keys.complete(idempotency_key, held.reservation_id)
            return run

        return self._hotel(step)

    def _drive(self, run: SagaRun) -> SagaRun:
        while run.state in UNFINISHED:
            try:
                if run.state == ROOM_RESERVED:
                    run = self._charge(run)
                elif run.state == CHARGED:
                    run = self._confirm(run)
                elif run.state == COMPENSATING:
                    run = self._refund(run)
                    if run.state == COMPENSATING:
                        return run
            except LostRace:
                latest = self._hotel(lambda work: work.runs.find(run.reservation_id))
                if latest is None:
                    return run
                run = latest
        return run

    def _charge(self, run: SagaRun) -> SagaRun:
        status = self._card.charge(run.charge_request, run.reservation_id, run.guest_email, run.amount)
        if status == ChargeStatus.CHARGED:
            self._after_charge(run.reservation_id)
            return self._move(replace(run, state=CHARGED), ROOM_RESERVED)
        if status == ChargeStatus.DECLINED:
            return self._not_booked(run, ROOM_RESERVED, Outcome.DEPOSIT_DECLINED, "deposit declined")
        return self._not_booked(
            run,
            ROOM_RESERVED,
            Outcome.DEPOSIT_UNCONFIRMED,
            "card company unavailable",
            next_state=COMPENSATING,
            refund_request=f"r-{run.reservation_id}",
        )

    def _confirm(self, run: SagaRun) -> SagaRun:
        def step(work: HotelWork) -> SagaRun:
            if work.service.can_confirm(run.reservation_id):
                done = replace(run, state=DONE, outcome=Outcome.BOOKED, note=None)
                if not work.runs.move(done, CHARGED):
                    raise LostRace()
                work.service.confirm(run.reservation_id)
                return done
            compensating = replace(
                run,
                state=COMPENSATING,
                refund_request=f"r-{run.reservation_id}",
                outcome=Outcome.ROOM_WITHDRAWN,
                note="room withdrawn before confirmation",
            )
            if not work.runs.move(compensating, CHARGED):
                raise LostRace()
            work.service.release(run.reservation_id)
            work.keys.release_for(run.reservation_id)
            return compensating

        updated = self._hotel(step)
        if updated.state == COMPENSATING:
            self._rooms_changed()
        return updated

    def _refund(self, run: SagaRun) -> SagaRun:
        refund_id = run.refund_request or f"r-{run.reservation_id}"
        status = self._card.refund(
            refund_id,
            run.charge_request,
            run.reservation_id,
            run.guest_email,
            run.amount,
        )
        if status == RefundStatus.REFUNDED:
            return self._move(replace(run, state=COMPENSATED, note=None), COMPENSATING)
        if status == RefundStatus.REFUSED:
            return self._move(
                replace(run, state=STUCK, note=f"refund {refund_id} refused: the card is closed"),
                COMPENSATING,
            )
        return run

    def _not_booked(
        self,
        run: SagaRun,
        from_state: str,
        outcome: Outcome,
        note: str,
        next_state: str = COMPENSATED,
        refund_request: str | None = None,
    ) -> SagaRun:
        def step(work: HotelWork) -> SagaRun:
            updated = replace(
                run,
                state=next_state,
                refund_request=refund_request,
                outcome=outcome,
                note=note,
            )
            if not work.runs.move(updated, from_state):
                raise LostRace()
            work.service.release(run.reservation_id)
            work.keys.release_for(run.reservation_id)
            return updated

        updated = self._hotel(step)
        self._rooms_changed()
        return updated

    def _move(self, run: SagaRun, from_state: str) -> SagaRun:
        def step(work: HotelWork) -> SagaRun:
            if not work.runs.move(run, from_state):
                raise LostRace()
            return run

        return self._hotel(step)

    @staticmethod
    def _answer(run: SagaRun) -> SagaAnswer:
        return SagaAnswer(reservation_id=run.reservation_id, outcome=run.outcome)
