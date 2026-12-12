"""P12c Step 2: tests for the transactional outbox relay and idempotent email service."""
from __future__ import annotations

import json
import unittest

from hotel_booking.notifications import Confirmation
from hotel_booking.notifications.broker import Delivery
from hotel_booking.notifications.email_service import handle
from hotel_booking.notifications.outbox import CONFIRMED_EVENT, Note, relay_one


class InMemoryOutbox:
    def __init__(self, notes: list[Note]) -> None:
        self._notes = list(notes)
        self.sent_ids: set[int] = set()

    def lock_next_unsent(self) -> Note | None:
        for note in self._notes:
            if note.id not in self.sent_ids:
                return note
        return None

    def mark_sent(self, note_id: int) -> None:
        self.sent_ids.add(note_id)


class InMemoryPublisher:
    def __init__(self) -> None:
        self.published: list[Note] = []

    def publish(self, note: Note) -> None:
        self.published.append(note)

    def reconnect(self) -> None:
        pass


class InMemoryEmailLog:
    def __init__(self) -> None:
        self.handled: set[int] = set()

    def record(self, note_id: int, reservation_id: str) -> bool:
        if note_id in self.handled:
            return False
        self.handled.add(note_id)
        return True


class RecordingSender:
    def __init__(self) -> None:
        self.sent: list[Confirmation] = []

    def send_confirmation(self, confirmation: Confirmation) -> None:
        self.sent.append(confirmation)


def sample_note(note_id: int = 9001, reservation_id: str = "R101") -> Note:
    payload = json.dumps(
        {
            "reservationId": reservation_id,
            "guestEmail": "maya@example.com",
            "room": "R7",
            "checkIn": "2026-11-12",
            "checkOut": "2026-11-14",
        }
    )
    return Note(note_id, CONFIRMED_EVENT, reservation_id, payload)


class OutboxTests(unittest.TestCase):
    def test_relay_publishes_one_unsent_note_and_marks_it_sent(self) -> None:
        note = sample_note()
        outbox = InMemoryOutbox([note])
        broker = InMemoryPublisher()

        self.assertTrue(relay_one(outbox, broker))
        self.assertEqual([note], broker.published)
        self.assertEqual({9001}, outbox.sent_ids)
        self.assertFalse(relay_one(outbox, broker))

    def test_relay_republishes_if_process_dies_before_marking_sent(self) -> None:
        note = sample_note(9002, "R102")
        outbox = InMemoryOutbox([note])
        broker = InMemoryPublisher()

        def crash(_note_id: int) -> None:
            raise RuntimeError("process crashed before marking sent")

        with self.assertRaises(RuntimeError):
            relay_one(outbox, broker, before_mark=crash)

        self.assertEqual([note], broker.published)
        self.assertEqual(set(), outbox.sent_ids)

        # On restart, the unsent note is published again and then marked sent.
        self.assertTrue(relay_one(outbox, broker))
        self.assertEqual([note, note], broker.published)
        self.assertEqual({9002}, outbox.sent_ids)

    def test_email_service_handles_duplicate_delivery_only_once(self) -> None:
        note = sample_note(9002, "R102")
        emails = InMemoryEmailLog()
        sender = RecordingSender()

        first = handle(Delivery("1-0", note), emails, sender)
        second = handle(Delivery("2-0", note), emails, sender)

        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(1, len(sender.sent))
        self.assertEqual("R102", sender.sent[0].reservation_id)


if __name__ == "__main__":
    unittest.main()
