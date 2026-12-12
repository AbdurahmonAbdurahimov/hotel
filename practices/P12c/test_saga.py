"""P12c Steps 3-4: tests for BookingSaga happy path, compensation, crash recovery, and stuck runs."""
from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from hotel_booking.api_saga import (
    COMPENSATED,
    DONE,
    ROOM_RESERVED,
    STUCK,
    BookingSaga,
    HotelWork,
    InMemorySagaLog,
    Outcome,
)
from hotel_booking.notifications import Confirmation
from hotel_booking.payments.internal import InMemoryCardCompany, STARTING_BALANCES
from hotel_booking.reservations import BookingService, DateRange, Guest, ReservationStatus
from hotel_booking.reservations.internal import InMemoryIdempotencyStore, InMemoryReservationStore
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import InMemoryFrontDesk

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
NORA = Guest("Nora", "nora@example.com")
ALI = Guest("Ali", "ali@example.com")
STAY = DateRange(date(2026, 11, 12), date(2026, 11, 14))


class RecordingSender:
    def __init__(self) -> None:
        self.sent: list[Confirmation] = []

    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent.append(confirmation)


def new_saga(after_charge=lambda _id: None):
    store = InMemoryReservationStore()
    keys = InMemoryIdempotencyStore()
    runs = InMemorySagaLog()
    front_desk = InMemoryFrontDesk()
    sender = RecordingSender()
    card = InMemoryCardCompany(STARTING_BALANCES)
    service = BookingService([R7, R8], store, front_desk, sender)
    work = HotelWork(service, keys, runs)
    saga = BookingSaga(lambda step: step(work), card, after_charge=after_charge)
    return saga, store, runs, front_desk, card, sender


class SagaTests(unittest.TestCase):
    def test_happy_path_books_room_charges_card_and_confirms(self) -> None:
        saga, store, runs, _, card, sender = new_saga()

        answer = saga.book(MAYA, R7, STAY)

        self.assertEqual(Outcome.BOOKED, answer.outcome)
        self.assertEqual("R101", answer.reservation_id)
        self.assertEqual(ReservationStatus.CONFIRMED, store.find("R101").status)
        self.assertEqual(DONE, runs.find("R101").state)
        self.assertEqual(Decimal(260), card.balances["maya@example.com"])
        self.assertEqual(["R101"], [c.reservation_id for c in sender.sent])

    def test_declined_deposit_releases_hold_without_refund(self) -> None:
        saga, store, runs, _, card, sender = new_saga()

        answer = saga.book(ALI, R7, STAY)

        self.assertEqual(Outcome.DEPOSIT_DECLINED, answer.outcome)
        self.assertEqual(ReservationStatus.CANCELLED, store.find("R101").status)
        self.assertEqual(COMPENSATED, runs.find("R101").state)
        self.assertEqual(Decimal(100), card.balances["ali@example.com"])
        self.assertEqual(["charge c-R101"], card.calls)
        self.assertEqual([], sender.sent)
        self.assertFalse(store.has_overlap(R7, STAY))

    def test_withdrawn_room_refunds_the_deposit_and_releases_hold(self) -> None:
        front_desk_ref: list[InMemoryFrontDesk] = []

        def withdraw_r8(_reservation_id: str) -> None:
            front_desk_ref[0].out_of_service.add("R8")

        saga, store, runs, front_desk, card, sender = new_saga(after_charge=withdraw_r8)
        front_desk_ref.append(front_desk)

        answer = saga.book(NORA, R8, STAY)

        self.assertEqual(Outcome.ROOM_WITHDRAWN, answer.outcome)
        self.assertEqual(ReservationStatus.CANCELLED, store.find("R101").status)
        self.assertEqual(COMPENSATED, runs.find("R101").state)
        self.assertEqual(Decimal(500), card.balances["nora@example.com"])
        self.assertEqual(["charge c-R101", "refund r-R101"], card.calls)
        self.assertEqual([], sender.sent)

    def test_crash_after_charge_recovers_without_double_charging(self) -> None:
        class Crash(RuntimeError):
            pass

        should_crash = [True]

        def crash_once(_reservation_id: str) -> None:
            if should_crash[0]:
                should_crash[0] = False
                raise Crash("stopped after card charge")

        saga, store, runs, _, card, sender = new_saga(after_charge=crash_once)

        with self.assertRaises(Crash):
            saga.book(NORA, R8, STAY)

        # Crash left R101 Pending and saga_runs in room_reserved, while card was already charged once.
        self.assertEqual(ReservationStatus.PENDING, store.find("R101").status)
        self.assertEqual(ROOM_RESERVED, runs.find("R101").state)
        self.assertEqual(Decimal(260), card.balances["nora@example.com"])

        recovered = saga.resume_unfinished()

        self.assertEqual([("R101", ROOM_RESERVED, DONE)], recovered)
        self.assertEqual(ReservationStatus.CONFIRMED, store.find("R101").status)
        self.assertEqual(Decimal(260), card.balances["nora@example.com"], "must not charge a second time")
        self.assertEqual(["charge c-R101", "charge c-R101"], card.calls)
        self.assertEqual(["R101"], [c.reservation_id for c in sender.sent])

    def test_refused_refund_leaves_the_saga_stuck_for_the_in_tray(self) -> None:
        class Crash(RuntimeError):
            pass

        should_crash = [True]

        def crash_once(_reservation_id: str) -> None:
            if should_crash[0]:
                should_crash[0] = False
                raise Crash("stopped after card charge")

        saga, store, runs, front_desk, card, _ = new_saga(after_charge=crash_once)

        with self.assertRaises(Crash):
            saga.book(NORA, R8, STAY)

        # While the process is down: R8 goes out of service and Nora closes her card.
        front_desk.out_of_service.add("R8")
        card.closed.add("nora@example.com")

        recovered = saga.resume_unfinished()

        self.assertEqual([("R101", ROOM_RESERVED, STUCK)], recovered)
        self.assertEqual(ReservationStatus.CANCELLED, store.find("R101").status)
        run = runs.find("R101")
        self.assertEqual(STUCK, run.state)
        self.assertEqual(Outcome.ROOM_WITHDRAWN, run.outcome)
        self.assertEqual("refund r-R101 refused: the card is closed", run.note)
        self.assertEqual(Decimal(260), card.balances["nora@example.com"])


if __name__ == "__main__":
    unittest.main()
