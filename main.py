"""P12c - Hotel booking: outbox, booking saga, and version vectors.

  python main.py             the HTTP API on http://localhost:5080 (HOTEL_PORT changes the port)
  python main.py --demo      the in-memory booking demo
  python main.py --race      the in-memory race demo
"""
from __future__ import annotations

import os
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, TypeVar

import uvicorn
from fastapi.responses import Response
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from hotel_booking.api import CountingReservationStore, Stats, create_app
from hotel_booking.api_cache import AvailabilityCache, RedisKeyValueStore
from hotel_booking.api_reads import ReadAnswer, ReadFrom, ReadYourWrites
from hotel_booking.api_saga import (
    BookingSaga,
    HotelWork,
    InMemorySagaLog,
    Outcome,
    PostgresSagaLog,
    SagaAnswer,
)
from hotel_booking.notifications import NotificationCounts
from hotel_booking.notifications.broker import RedisStreamBroker
from hotel_booking.notifications.email_service import EmailService
from hotel_booking.notifications.internal import EmailNotificationSender
from hotel_booking.notifications.outbox import OutboxNotificationSender, OutboxRelay
from hotel_booking.payments.internal import InMemoryCardCompany, PostgresCardCompany, STARTING_BALANCES
from hotel_booking.reservations import BookingService, DateRange, Guest, IdempotencyStore
from hotel_booking.reservations.internal import (
    InMemoryIdempotencyStore,
    InMemoryReservationStore,
    PostgresIdempotencyStore,
    PostgresReservationStore,
)
from hotel_booking.rooms import Room
from hotel_booking.rooms.internal import (
    InMemoryFrontDesk,
    InMemoryRoomCatalog,
    PostgresFrontDesk,
    PostgresRoomCatalog,
)

R7 = Room("R7", "Standard")
R8 = Room("R8", "Deluxe")
MAYA = Guest("Maya", "maya@example.com")
OMAR = Guest("Omar", "omar@example.com")
NORA = Guest("Nora", "nora@example.com")

# The wiring: the only app code that imports the internal modules.
CATALOG = InMemoryRoomCatalog([R7, R8])
T = TypeVar("T")


def nov(check_in: int, check_out: int) -> DateRange:
    return DateRange(date(2026, 11, check_in), date(2026, 11, check_out))


def names(rooms: list[Room]) -> str:
    return ", ".join(room.number for room in rooms)


def _in_memory_saga(slow_step_seconds: float = 0):
    store = InMemoryReservationStore()
    keys = InMemoryIdempotencyStore()
    runs = InMemorySagaLog()
    front_desk = InMemoryFrontDesk()
    email = EmailNotificationSender()
    card = InMemoryCardCompany(STARTING_BALANCES)
    service = BookingService(CATALOG.all(), store, front_desk, email, slow_step_seconds=slow_step_seconds)
    work = HotelWork(service, keys, runs)
    saga = BookingSaga(lambda step: step(work), card)
    return saga, service, store, email


def _describe_answer(answer: SagaAnswer) -> str:
    if answer.refused:
        return answer.refused
    if answer.outcome is Outcome.BOOKED:
        # R2: the guest still hears "Accepted <id>", as in P03; "Booked" is the saga's own word.
        return f"Accepted {answer.reservation_id}"
    if answer.outcome is not None:
        return f"{answer.outcome.value} {answer.reservation_id}"
    return "InProgress"


def run_demo() -> None:
    saga, service, _, email = _in_memory_saga()

    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya books R7 12-14 Nov: {_describe_answer(saga.book(MAYA, R7, nov(12, 14)))}")
    print(f"Omar books R7 13-15 Nov: {_describe_answer(saga.book(OMAR, R7, nov(13, 15)))}")
    print(f"Nora books R7 14-16 Nov: {_describe_answer(saga.book(NORA, R7, nov(14, 16)))}")
    print(f"Omar books R8 15-15 Nov: {_describe_answer(saga.book(OMAR, R8, nov(15, 15)))}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Maya cancels R101: {service.cancel('R101')}")
    print(f"Free rooms 12-14 Nov: {names(service.find_free_rooms(nov(12, 14)))}")
    print(f"Confirmation emails sent: {email.sent}")


def run_race() -> None:
    saga, _, store, _ = _in_memory_saga(slow_step_seconds=0.5)
    stay = nov(12, 14)
    results: dict[str, SagaAnswer] = {}

    print("Maya and Omar both book R7 for 12-14 Nov at the same moment...")
    maya_request = threading.Thread(target=lambda: results.update(Maya=saga.book(MAYA, R7, stay)))
    omar_request = threading.Thread(target=lambda: results.update(Omar=saga.book(OMAR, R7, stay)))
    maya_request.start()
    time.sleep(0.1)  # Omar clicks a moment after Maya
    omar_request.start()
    maya_request.join()
    omar_request.join()

    print(f"Maya: {_describe_answer(results['Maya'])}")
    print(f"Omar: {_describe_answer(results['Omar'])}")
    confirmed = store.count_confirmed(R7, stay)
    print(f"Confirmed reservations for R7 on 12-14 Nov: {confirmed}")
    print(
        "Double booking! Both requests checked before either one saved."
        if confirmed > 1
        else "Only one guest has R7."
    )


def _load_dotenv() -> None:
    env_file = Path(".env")
    if not env_file.is_file():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def run_api() -> None:
    from redis import Redis
    from redis.backoff import NoBackoff
    from redis.exceptions import RedisError
    from redis.retry import Retry

    _load_dotenv()

    # The wiring for the web app: PostgreSQL, its replica, the card company database, the cache,
    # and the Redis stream broker from docker-compose.yml.
    engine = create_engine(
        f"postgresql+psycopg://hotel:hotel@localhost:{os.getenv('HOTEL_DB_PORT', '5432')}/hotel",
        pool_pre_ping=True,
    )
    replica = create_engine(
        f"postgresql+psycopg://hotel:hotel@localhost:{os.getenv('HOTEL_REPLICA_PORT', '5433')}/hotel",
        connect_args={"connect_timeout": 1},
    )
    payments_url = f"postgresql+psycopg://hotel:hotel@localhost:{os.getenv('HOTEL_PAYMENTS_PORT', '5434')}/payments"
    payments = create_engine(payments_url, pool_pre_ping=True, connect_args={"connect_timeout": 2})

    rooms = PostgresRoomCatalog(engine).all()
    email = EmailNotificationSender(send_seconds=float(os.getenv("HOTEL_EMAIL_SECONDS", "0")))
    stats = Stats()
    redis = Redis(host="localhost", port=int(os.getenv("HOTEL_REDIS_PORT", "6379")), decode_responses=True)
    redis.ping()  # stop here if Redis cache is not running
    cache = AvailabilityCache(RedisKeyValueStore(redis))
    slow_step = float(os.getenv("HOTEL_SLOW_STEP", "0"))
    own_writes = ReadYourWrites(
        lambda: datetime.now(timezone.utc),
        timedelta(seconds=float(os.getenv("HOTEL_READ_YOUR_WRITES_SECONDS", "5"))),
    )

    def hotel(work: Callable[[HotelWork], T]) -> T:
        with Session(engine) as session, session.begin():
            store = PostgresReservationStore(session, rooms)
            service = BookingService(
                rooms,
                CountingReservationStore(store, stats),
                PostgresFrontDesk(session),
                OutboxNotificationSender(session),
                slow_step_seconds=slow_step,
            )
            result = work(HotelWork(service, PostgresIdempotencyStore(session), PostgresSagaLog(session)))
            store.save_changes()
            return result

    def after_charge(reservation_id: str) -> None:
        if os.getenv("HOTEL_CRASH_AFTER_CHARGE") == "1":
            print(
                f"HOTEL_CRASH_AFTER_CHARGE: c-{reservation_id} was charged; "
                "stopping before saga_runs leaves room_reserved.",
                flush=True,
            )
            os._exit(1)

    def rooms_changed() -> None:
        try:
            cache.invalidate()
        except RedisError:
            pass

    card = PostgresCardCompany(payments)
    saga = BookingSaga(hotel, card, after_charge=after_charge, rooms_changed=rooms_changed)

    def before_mark(note_id: int) -> None:
        if os.getenv("HOTEL_CRASH_BEFORE_MARK") == "1":
            print(
                f"HOTEL_CRASH_BEFORE_MARK: note {note_id} is on the broker; "
                "stopping before marking it sent in the outbox.",
                flush=True,
            )
            os._exit(1)

    broker_port = int(os.getenv("HOTEL_BROKER_PORT", "6380"))

    def new_broker() -> RedisStreamBroker:
        return RedisStreamBroker(
            lambda: Redis(
                host="localhost",
                port=broker_port,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
                retry=Retry(NoBackoff(), 0),
            )
        )

    relay = OutboxRelay(engine, new_broker(), before_mark=before_mark)
    emails = EmailService(engine, new_broker(), email)

    def unit_of_work(work: Callable[[BookingService, IdempotencyStore], Response]) -> Response:
        # Commits whenever work returns normally so cancel updates and EditClash rows persist.
        with Session(engine) as session, session.begin():
            store = PostgresReservationStore(session, rooms)
            keys = PostgresIdempotencyStore(session)
            answer = work(
                BookingService(
                    rooms,
                    CountingReservationStore(store, stats),
                    PostgresFrontDesk(session),
                    OutboxNotificationSender(session),
                    slow_step_seconds=slow_step,
                ),
                keys,
            )
            store.save_changes()
            return answer

    def read_on(database: Engine, work: Callable[[BookingService], object]) -> object:
        with Session(database) as session:
            store = PostgresReservationStore(session, rooms)
            return work(
                BookingService(
                    rooms,
                    CountingReservationStore(store, stats),
                    PostgresFrontDesk(session),
                    OutboxNotificationSender(session),
                )
            )

    def reads(wanted: ReadFrom, work: Callable[[BookingService], object]) -> ReadAnswer:
        if wanted == ReadFrom.REPLICA:
            try:
                return ReadAnswer(read_on(replica, work), ReadFrom.REPLICA)
            except OperationalError as error:
                print(
                    f"The replica did not answer ({' '.join(str(error.orig).split())}); reading from the primary."
                )
        return ReadAnswer(read_on(engine, work), ReadFrom.PRIMARY)

    # P12c Step 4: finish any saga runs left behind by a crash before serving new traffic.
    for reservation_id, found, ended in saga.resume_unfinished():
        print(f"Recovery: {reservation_id} was {found}, now {ended}.", flush=True)

    relay.start()
    emails.start()
    try:
        uvicorn.run(
            create_app(
                rooms,
                unit_of_work,
                saga,
                stats,
                cache,
                lambda: NotificationCounts(0, 0, 0, 0),
                reads,
                own_writes,
            ),
            host="localhost",
            port=int(os.getenv("HOTEL_PORT", "5080")),
        )
    finally:
        relay.stop()
        emails.stop()


if __name__ == "__main__":
    if "--race" in sys.argv:
        run_race()
    elif "--demo" in sys.argv:
        run_demo()
    else:
        run_api()
