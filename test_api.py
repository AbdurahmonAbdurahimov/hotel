"""API tests: HTTP in, HTTP out, with reservations, saga, card company, and cache in memory.

Run them with the other tests from the project folder:  python -m unittest -v
"""
import threading
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from hotel_booking.api import CountingReservationStore, Stats, create_app, to_http
from hotel_booking.api_cache import AvailabilityCache
from hotel_booking.api_reads import READ_FROM_HEADER, ReadAnswer, ReadFrom, ReadYourWrites
from hotel_booking.api_retry import with_backoff
from hotel_booking.api_saga import BookingSaga, HotelWork, InMemorySagaLog, Outcome, SagaAnswer
from hotel_booking.notifications.internal import EmailNotificationSender
from hotel_booking.payments.internal import InMemoryCardCompany, STARTING_BALANCES
from hotel_booking.reservations import BookingService, DateRange, ReservationStatus
from hotel_booking.reservations.internal import InMemoryIdempotencyStore, InMemoryReservationStore
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import InMemoryFrontDesk

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
SEARCH = "/rooms/availability?checkIn=2026-11-12&checkOut=2026-11-14"
MAYA = {"guestName": "Maya", "guestEmail": "maya@example.com", "room": "R7", "checkIn": "2026-11-12", "checkOut": "2026-11-14"}
OMAR = {"guestName": "Omar", "guestEmail": "omar@example.com", "room": "R7", "checkIn": "2026-11-13", "checkOut": "2026-11-15"}
BOTH_FREE = (
    '{"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R7","type":"Standard"},'
    '{"number":"R8","type":"Deluxe"}],"next":null}'
)
ONLY_R8 = '{"checkIn":"2026-11-12","checkOut":"2026-11-14","rooms":[{"number":"R8","type":"Deluxe"}],"next":null}'


class InMemoryKeyValueStore:
    """Redis's three commands on a dictionary. The tests run in a second, so the 30 s TTL never ends."""

    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self._values.get(key)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._values[key] = value

    def increment(self, key: str) -> None:
        self._values[key] = str(int(self._values.get(key, "0")) + 1)


class TestClock:
    """A clock the test moves by hand, for the read-your-writes window."""

    def __init__(self) -> None:
        self.now = datetime(2026, 11, 12, 9, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now


def read(client: TestClient, path: str, after=None):
    client.cookies.clear()
    cookie = after.headers.get("set-cookie") if after is not None else None
    return client.get(path, headers={"Cookie": cookie.split(";")[0]} if cookie else {})


def answered_by(response) -> str:
    return response.headers[READ_FROM_HEADER]


def new_app(
    slow_step_seconds: float = 0,
    replica_is_behind: bool = False,
    clock=None,
    card=None,
):
    stats = Stats()
    store = InMemoryReservationStore()
    replica = InMemoryReservationStore() if replica_is_behind else store
    keys = InMemoryIdempotencyStore()
    runs = InMemorySagaLog()
    front_desk = InMemoryFrontDesk()
    card_company = card if card is not None else InMemoryCardCompany(STARTING_BALANCES)
    cache = AvailabilityCache(InMemoryKeyValueStore())
    service = BookingService(
        [R7, R8],
        CountingReservationStore(store, stats),
        front_desk,
        EmailNotificationSender(),
        slow_step_seconds=slow_step_seconds,
    )
    work = HotelWork(service, keys, runs)
    saga = BookingSaga(lambda step: step(work), card_company, rooms_changed=cache.invalidate)

    def unit_of_work(handler):
        return handler(service, keys)

    def reads(wanted: ReadFrom, reader):
        source = store if wanted == ReadFrom.PRIMARY else replica
        return ReadAnswer(
            reader(
                BookingService(
                    [R7, R8],
                    CountingReservationStore(source, stats),
                    front_desk,
                    EmailNotificationSender(),
                )
            ),
            wanted,
        )

    own_writes = ReadYourWrites(clock or (lambda: datetime.now(timezone.utc)), timedelta(seconds=5))
    app = create_app(
        [R7, R8],
        unit_of_work,
        saga,
        stats,
        cache,
        reads=reads,
        own_writes=own_writes,
    )
    return app, store


def new_client() -> TestClient:
    app, _ = new_app()
    return TestClient(app)


class ApiTests(unittest.TestCase):
    def test_search_answers_200_with_the_free_rooms(self):
        response = new_client().get(SEARCH)
        self.assertEqual(200, response.status_code)
        self.assertEqual(BOTH_FREE, response.text)

    def test_booking_answers_201_then_409_for_a_shared_night(self):
        client = new_client()
        first = client.post("/reservations", json=MAYA)
        self.assertEqual(201, first.status_code)
        self.assertEqual('{"id":"R101","status":"Confirmed","notificationFailed":false}', first.text)
        second = client.post("/reservations", json=OMAR)
        self.assertEqual(409, second.status_code)
        self.assertEqual("Unavailable", second.json()["title"])

    def test_wrong_dates_answer_400_with_problem_details(self):
        response = new_client().post(
            "/reservations",
            json={**OMAR, "room": "R8", "checkIn": "2026-11-15", "checkOut": "2026-11-15"},
        )
        self.assertEqual(400, response.status_code)
        self.assertEqual("application/problem+json", response.headers["content-type"])
        self.assertEqual('{"title":"InvalidDates","status":400,"detail":"checkOut must be after checkIn."}', response.text)

    def test_cancel_answers_204_then_404(self):
        client = new_client()
        client.post("/reservations", json=MAYA)
        self.assertEqual(204, client.delete("/reservations/R101").status_code)
        second = client.delete("/reservations/R101")
        self.assertEqual(404, second.status_code)
        self.assertEqual("NotFound", second.json()["title"])

    def test_the_second_search_is_answered_by_the_cache(self):
        client = new_client()
        first = client.get(SEARCH)
        second = client.get(SEARCH)
        self.assertEqual(first.text, second.text)
        self.assertEqual('{"searches":2,"databaseQueries":2,"cacheHits":1,"cacheMisses":1}', client.get("/stats").text)

    def test_a_booking_and_a_cancel_make_the_next_search_fresh(self):
        client = new_client()
        self.assertEqual(BOTH_FREE, client.get(SEARCH).text)
        self.assertEqual(201, client.post("/reservations", json=MAYA).status_code)
        self.assertEqual(ONLY_R8, client.get(SEARCH).text)
        self.assertEqual(204, client.delete("/reservations/R101").status_code)
        self.assertEqual(BOTH_FREE, client.get(SEARCH).text)

    def test_two_bookings_at_the_same_moment_give_the_room_one_reservation(self) -> None:
        """Step 1's race, as a test. Both requests pass the pre-check; only one may be saved."""
        app, store = new_app(slow_step_seconds=0.3)
        client = TestClient(app)
        answers: dict[str, int] = {}

        maya = threading.Thread(target=lambda: answers.update(maya=client.post("/reservations", json=MAYA).status_code))
        omar = threading.Thread(target=lambda: answers.update(omar=client.post("/reservations", json=OMAR).status_code))
        maya.start()
        omar.start()
        maya.join()
        omar.join()

        self.assertEqual([201, 409], sorted(answers.values()))
        stay = DateRange(date(2026, 11, 12), date(2026, 11, 14))
        self.assertEqual(1, store.count_confirmed(R7, stay))

    def test_a_retry_with_the_same_idempotency_key_returns_the_first_booking(self) -> None:
        client = new_client()
        first = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "maya-key-1"})
        retry = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "maya-key-1"})
        self.assertEqual(201, first.status_code)
        self.assertEqual(201, retry.status_code)
        self.assertEqual(first.json()["id"], retry.json()["id"])

    def test_reusing_an_idempotency_key_for_a_different_request_returns_422(self) -> None:
        client = new_client()
        first = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "shared-key"})
        self.assertEqual(201, first.status_code)
        second = client.post("/reservations", json=OMAR, headers={"Idempotency-Key": "shared-key"})
        self.assertEqual(422, second.status_code)
        self.assertEqual("IdempotencyKeyReused", second.json()["title"])

    def test_a_refused_booking_releases_its_idempotency_key(self) -> None:
        client = new_client()
        bad = client.post(
            "/reservations",
            json={**MAYA, "checkIn": "2026-11-15", "checkOut": "2026-11-15"},
            headers={"Idempotency-Key": "retry-key"},
        )
        self.assertEqual(400, bad.status_code)
        fixed = client.post("/reservations", json=MAYA, headers={"Idempotency-Key": "retry-key"})
        self.assertEqual(201, fixed.status_code)

    def test_the_retry_helper_stops_at_its_deadline(self) -> None:
        attempts = 0
        slept = 0
        clock = 0
        attempt_ms = 0

        def operation() -> str:
            nonlocal attempts, clock
            attempts += 1
            clock += attempt_ms
            raise RuntimeError("the server never answered")

        def sleep(ms: int) -> None:
            nonlocal slept, clock
            slept += ms
            clock += ms

        with self.assertRaises(RuntimeError) as failure:
            with_backoff(operation, deadline_ms=1000, wait=lambda ceiling: ceiling, sleep=sleep, now=lambda: clock)

        self.assertEqual("the server never answered", str(failure.exception))
        self.assertEqual(4, attempts)
        self.assertEqual(700, slept)

        attempts, slept, clock, attempt_ms = 0, 0, 0, 300
        with self.assertRaises(RuntimeError):
            with_backoff(operation, deadline_ms=1000, wait=lambda ceiling: ceiling, sleep=sleep, now=lambda: clock)

        self.assertEqual(3, attempts)
        self.assertEqual(300, slept)

    def test_a_guest_can_view_her_booking_after_booking(self) -> None:
        client = new_client()
        booked = client.post("/reservations", json=MAYA)
        self.assertEqual(201, booked.status_code)
        page = read(client, "/reservations/R101", after=booked)
        self.assertEqual(200, page.status_code)
        self.assertEqual(
            {
                "id": "R101",
                "room": "R7",
                "checkIn": "2026-11-12",
                "checkOut": "2026-11-14",
                "status": "Confirmed",
                "specialRequest": None,
                "version": {},
            },
            page.json(),
        )
        missing = read(client, "/reservations/R999", after=booked)
        self.assertEqual(404, missing.status_code)
        self.assertEqual("NotFound", missing.json()["title"])

    def test_a_guest_sees_her_own_booking_while_the_replica_is_behind(self) -> None:
        client = TestClient(new_app(replica_is_behind=True)[0])
        booked = client.post("/reservations", json=MAYA)

        page = read(client, "/reservations/R101", after=booked)

        self.assertEqual(200, page.status_code)
        self.assertEqual("primary", answered_by(page))

    def test_someone_who_has_not_written_reads_the_replica(self) -> None:
        client = TestClient(new_app(replica_is_behind=True)[0])
        client.post("/reservations", json=MAYA)

        page = read(client, "/reservations/R101")

        self.assertEqual(404, page.status_code)
        self.assertEqual("replica", answered_by(page))

    def test_her_reads_go_back_to_the_replica_when_the_window_ends(self) -> None:
        clock = TestClock()
        client = TestClient(new_app(replica_is_behind=True, clock=clock)[0])
        booked = client.post("/reservations", json=MAYA)

        clock.now += timedelta(seconds=4.9)
        self.assertEqual("primary", answered_by(read(client, "/reservations/R101", after=booked)))

        clock.now += timedelta(seconds=0.2)
        self.assertEqual("replica", answered_by(read(client, "/reservations/R101", after=booked)))


class DepositTests(unittest.TestCase):
    """A booking takes 120 EUR a night from the guest's card, or cancels the hold."""

    def test_a_booking_takes_the_deposit(self) -> None:
        card = InMemoryCardCompany(STARTING_BALANCES)
        client = TestClient(new_app(card=card)[0])

        booked = client.post("/reservations", json=MAYA)  # R7, 12-14 November: two nights

        self.assertEqual(201, booked.status_code)
        self.assertEqual({"c-R101": ("maya@example.com", Decimal(240))}, card.charges)
        self.assertEqual(Decimal(260), card.balances["maya@example.com"], "500 - 240")

    def test_a_declined_deposit_releases_the_hold_and_takes_no_money(self) -> None:
        card = InMemoryCardCompany(STARTING_BALANCES)
        app, store = new_app(card=card)
        client = TestClient(app)

        # Ali has 100 EUR on his card; two nights cost 240.
        refused = client.post("/reservations", json=dict(MAYA, guestName="Ali", guestEmail="ali@example.com"))

        self.assertEqual(402, refused.status_code)
        self.assertEqual("DepositDeclined", refused.json()["title"])
        self.assertEqual(ReservationStatus.CANCELLED, store.find("R101").status)
        self.assertEqual(0, store.count_confirmed(R7, DateRange(date(2026, 11, 12), date(2026, 11, 14))))
        self.assertEqual(Decimal(100), card.balances["ali@example.com"], "and no money was taken")


class SagaAnswerTests(unittest.TestCase):
    """P12c Step 3: HTTP mapping of every SagaAnswer."""

    def test_saga_answers_map_to_expected_http_statuses_and_headers(self) -> None:
        in_progress = to_http(SagaAnswer(in_progress=True))
        self.assertEqual(409, in_progress.status_code)
        self.assertEqual("1", in_progress.headers["Retry-After"])
        self.assertIn(b'"BookingInProgress"', in_progress.body)

        withdrawn = to_http(SagaAnswer(reservation_id="R103", outcome=Outcome.ROOM_WITHDRAWN))
        self.assertEqual(409, withdrawn.status_code)
        self.assertIn(b'"RoomWithdrawn"', withdrawn.body)

        unconfirmed = to_http(SagaAnswer(reservation_id="R104", outcome=Outcome.DEPOSIT_UNCONFIRMED))
        self.assertEqual(503, unconfirmed.status_code)
        self.assertIn(b'"DepositUnconfirmed"', unconfirmed.body)


class SpecialRequestTests(unittest.TestCase):
    """P12c Step 5: version-vector guarded special request edits."""

    def test_editing_a_special_request_saves_text_and_advances_version(self) -> None:
        client = new_client()
        client.post("/reservations", json=MAYA)

        saved = client.put(
            "/reservations/R101/special-request",
            json={"specialRequest": "late checkout", "basedOn": {}},
        )

        self.assertEqual(200, saved.status_code)
        self.assertEqual({"id": "R101", "specialRequest": "late checkout", "version": {"A": 1}}, saved.json())
        page = read(client, "/reservations/R101", after=saved)
        self.assertEqual("late checkout", page.json()["specialRequest"])
        self.assertEqual({"A": 1}, page.json()["version"])

    def test_a_stale_edit_is_refused_without_changing_the_saved_request(self) -> None:
        app, store = new_app()
        client = TestClient(app)
        client.post("/reservations", json=MAYA)
        client.put("/reservations/R101/special-request", json={"specialRequest": "late checkout", "basedOn": {}})

        stale = client.put(
            "/reservations/R101/special-request",
            json={"specialRequest": "early check-in", "basedOn": {}},
        )

        self.assertEqual(409, stale.status_code)
        self.assertEqual("VersionStale", stale.json()["title"])
        self.assertEqual("late checkout", store.find("R101").special_request)
        self.assertEqual({"A": 1}, store.find("R101").version)
        self.assertEqual([], store.clashes)

    def test_a_concurrent_edit_records_the_clash_and_keeps_the_saved_request(self) -> None:
        app, store = new_app()
        client = TestClient(app)
        client.post("/reservations", json=MAYA)
        client.put("/reservations/R101/special-request", json={"specialRequest": "late checkout", "basedOn": {}})

        clash = client.put(
            "/reservations/R101/special-request",
            json={"specialRequest": "extra bed", "basedOn": {"B": 1}},
        )

        self.assertEqual(409, clash.status_code)
        self.assertEqual("EditClash", clash.json()["title"])
        self.assertEqual("late checkout", store.find("R101").special_request)
        self.assertEqual({"A": 1}, store.find("R101").version)
        self.assertEqual(
            [("R101", "late checkout", {"A": 1}, "extra bed", {"B": 1})],
            store.clashes,
        )


class FrontendTests(unittest.TestCase):
    """Minimalist frontend assets served directly from FastAPI."""

    def test_frontend_html_css_and_js_are_served(self) -> None:
        client = new_client()
        page = client.get("/")
        self.assertEqual(200, page.status_code)
        self.assertIn("text/html", page.headers["content-type"])
        self.assertIn("Atelier Hotel", page.text)

        css = client.get("/static/styles.css")
        self.assertEqual(200, css.status_code)
        self.assertIn("text/css", css.headers["content-type"])

        js = client.get("/static/app.js")
        self.assertEqual(200, js.status_code)
        self.assertIn("/reservations", js.text)


if __name__ == "__main__":
    unittest.main()
