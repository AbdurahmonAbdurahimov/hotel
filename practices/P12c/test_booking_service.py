"""Tests for the booking service and bounded notification queue.

Run them from the project folder:  python -m unittest -v
"""
import time
import unittest
from datetime import date

from hotel_booking.notifications import Confirmation
from hotel_booking.notifications.internal import (
    EmailNotificationSender,
    QueuedNotificationSender,
    SmsNotificationSender,
)
from hotel_booking.reservations import (
    BookingService,
    DateRange,
    Guest,
    OverlapRejected,
    Reservation,
    ReservationStatus,
)
from hotel_booking.reservations.internal import InMemoryReservationStore
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import InMemoryFrontDesk

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
OMAR = Guest("Omar", "omar@example.com")
NORA = Guest("Nora", "nora@example.com")


def nov(check_in: int, check_out: int) -> DateRange:
    return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))


class FakeNotificationSender:
    """A stand-in sender for tests: remembers what it would send, or fails on purpose."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[str] = []

    def send_confirmation(self, confirmation) -> None:
        if self.fail:
            raise RuntimeError("The outbox write failed.")
        self.sent.append(confirmation.reservation_id)


def new_service(failing_sender: bool = False):
    """Builds BookingService with in-memory store, front desk, and fake notification sender."""
    store = InMemoryReservationStore()
    front_desk = InMemoryFrontDesk()
    sender = FakeNotificationSender(failing_sender)
    return BookingService([R7, R8], store, front_desk, sender), store, sender


def book(service: BookingService, guest: Guest, room: Room, stay: DateRange):
    held = service.hold(guest, room, stay)
    if held.outcome == "Held" and held.reservation_id is not None:
        service.confirm(held.reservation_id)
    return held


class BookingServiceTests(unittest.TestCase):
    def test_maya_gets_r7_when_it_is_free(self):
        service, store, _ = new_service()
        self.assertEqual("Held R101", str(book(service, MAYA, R7, nov(12, 14))))
        self.assertEqual(ReservationStatus.CONFIRMED, store.find("R101").status)

    def test_omar_is_refused_when_a_night_is_shared(self):
        service, store, _ = new_service()
        book(service, MAYA, R7, nov(12, 14))
        self.assertEqual("Unavailable", str(service.hold(OMAR, R7, nov(13, 15))))
        self.assertEqual(1, store.count())

    def test_nora_can_arrive_on_the_day_maya_leaves(self):
        service, _, _ = new_service()
        book(service, MAYA, R7, nov(12, 14))
        self.assertEqual("Held R102", str(book(service, NORA, R7, nov(14, 16))))

    def test_check_out_must_be_after_check_in(self):
        service, store, _ = new_service()
        self.assertEqual("InvalidDates", str(service.hold(OMAR, R8, nov(15, 15))))
        self.assertEqual(0, store.count())

    def test_cancelling_frees_the_room_again(self):
        service, _, _ = new_service()
        book(service, MAYA, R7, nov(12, 14))
        self.assertTrue(service.cancel("R101"))
        self.assertIn(R7, service.find_free_rooms(nov(12, 14)))

    def test_one_confirmation_per_accepted_booking(self):
        service, _, sender = new_service()
        book(service, MAYA, R7, nov(12, 14))
        book(service, OMAR, R7, nov(13, 15))
        book(service, NORA, R7, nov(14, 16))
        self.assertEqual(["R101", "R102"], sender.sent)

    def test_a_failed_outbox_write_raises_so_confirmation_does_not_silently_drop_it(self):
        service, _, _ = new_service(failing_sender=True)
        held = service.hold(MAYA, R7, nov(12, 14))
        self.assertEqual("Held R101", str(held))
        with self.assertRaises(RuntimeError):
            service.confirm("R101")

    def test_sms_confirmations_need_no_change_to_booking_service(self):
        sms = SmsNotificationSender()
        service = BookingService([R7, R8], InMemoryReservationStore(), InMemoryFrontDesk(), sms)
        book(service, MAYA, R7, nov(12, 14))
        self.assertEqual(1, sms.sent)

    def test_the_store_refuses_an_overlapping_save_even_without_the_pre_check(self) -> None:
        store = InMemoryReservationStore()
        stay = DateRange(date(2026, 11, 12), date(2026, 11, 14))
        store.save(Reservation("R101", Guest("Maya", "maya@example.com"), R7, stay))

        overlapping = Reservation(
            "R102",
            Guest("Omar", "omar@example.com"),
            R7,
            DateRange(date(2026, 11, 13), date(2026, 11, 15)),
        )
        with self.assertRaises(OverlapRejected):
            store.save(overlapping)
        self.assertEqual(1, store.count_confirmed(R7, stay))

    @staticmethod
    def _confirmation(number: int) -> Confirmation:
        return Confirmation(f"R{101 + number}", "maya@example.com", "R7", date(2026, 11, 12), date(2026, 11, 14))

    def test_a_booking_does_not_wait_for_a_slow_confirmation(self):
        slow = EmailNotificationSender(send_seconds=1)
        notifications = QueuedNotificationSender(slow, capacity=10, workers=1)
        self.addCleanup(notifications.close, False)

        started = time.monotonic()
        notifications.send_confirmation(self._confirmation(1))
        handed_over = time.monotonic() - started

        self.assertLess(handed_over, 0.1, "handing the email to the queue must be immediate")
        self.assertEqual(0, slow.sent, "and the email has not been sent yet")
        self.assertEqual(1, notifications.counts().accepted)

    def test_a_burst_larger_than_the_bound_is_refused_and_counted(self):
        notifications = QueuedNotificationSender(EmailNotificationSender(send_seconds=1), capacity=10, workers=1)
        self.addCleanup(notifications.close, False)

        for number in range(30):
            notifications.send_confirmation(self._confirmation(number))

        counts = notifications.counts()
        self.assertEqual(30, counts.accepted + counts.rejected)
        self.assertLessEqual(counts.queued, 10)
        self.assertGreater(counts.rejected, 0)
        in_flight = counts.accepted - counts.completed - counts.queued
        self.assertGreaterEqual(in_flight, 0)
        self.assertLessEqual(in_flight, 1)

    def test_a_drained_shutdown_finishes_everything_it_accepted(self):
        slow = EmailNotificationSender(send_seconds=0.02)
        notifications = QueuedNotificationSender(slow, capacity=10, workers=1)
        for number in range(10):
            notifications.send_confirmation(self._confirmation(number))

        notifications.close(drain=True)

        counts = notifications.counts()
        self.assertEqual(10, counts.accepted)
        self.assertEqual(10, counts.completed)
        self.assertEqual(0, counts.queued)
        self.assertEqual(10, slow.sent)


if __name__ == "__main__":
    unittest.main()
