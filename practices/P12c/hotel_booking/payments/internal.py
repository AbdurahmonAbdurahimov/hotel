"""Internal implementations of CardCompany: in-memory for tests and PostgreSQL for the payments DB."""
from __future__ import annotations

import threading
from collections.abc import Mapping
from decimal import Decimal

from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError, OperationalError

from hotel_booking.payments import ChargeStatus, RefundStatus

# PostgreSQL SQLSTATE classes meaning the server could not be reached or stopped answering.
UNREACHABLE_CLASSES = ("08", "57")
UNIQUE_VIOLATION = "23505"

# The same starting balances as db/payments.sql, for the in-memory tests and demos.
STARTING_BALANCES: dict[str, Decimal] = {
    "maya@example.com": Decimal(500),
    "omar@example.com": Decimal(500),
    "nora@example.com": Decimal(500),
    "ali@example.com": Decimal(100),
}


class RefundRefused(Exception):
    """Raised inside a refund transaction when the card is closed so the transaction rolls back."""


class InMemoryCardCompany:
    """Thread-safe stand-in for the card company. Each request_id is applied at most once."""

    def __init__(
        self,
        balances: Mapping[str, Decimal],
        closed: set[str] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self.balances: dict[str, Decimal] = dict(balances)
        self.closed: set[str] = set(closed or ())
        self.charges: dict[str, tuple[str, Decimal]] = {}
        self.calls: list[str] = []
        self._charge_outcomes: dict[str, ChargeStatus] = {}
        self._refund_outcomes: dict[str, RefundStatus] = {}

    def charge(
        self,
        request_id: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> ChargeStatus:
        with self._lock:
            self.calls.append(f"charge {request_id}")
            if request_id in self._charge_outcomes:
                return self._charge_outcomes[request_id]
            if guest_email in self.closed or self.balances.get(guest_email, Decimal(0)) < amount:
                self._charge_outcomes[request_id] = ChargeStatus.DECLINED
                return ChargeStatus.DECLINED
            self.balances[guest_email] -= amount
            self.charges[request_id] = (guest_email, amount)
            self._charge_outcomes[request_id] = ChargeStatus.CHARGED
            return ChargeStatus.CHARGED

    def refund(
        self,
        request_id: str,
        charge_request: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> RefundStatus:
        with self._lock:
            self.calls.append(f"refund {request_id}")
            if request_id in self._refund_outcomes:
                return self._refund_outcomes[request_id]
            if charge_request not in self.charges:
                self._refund_outcomes[request_id] = RefundStatus.REFUNDED
                return RefundStatus.REFUNDED
            if guest_email in self.closed:
                return RefundStatus.REFUSED
            self.balances[guest_email] += amount
            self._refund_outcomes[request_id] = RefundStatus.REFUNDED
            return RefundStatus.REFUNDED


class PostgresCardCompany:
    """Talks to the separate payments PostgreSQL database; every call is its own transaction."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def charge(
        self,
        request_id: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> ChargeStatus:
        try:
            with self._engine.begin() as connection:
                existing = connection.execute(
                    text("SELECT kind FROM charges WHERE request_id = :request_id"),
                    {"request_id": request_id},
                ).first()
                if existing is not None:
                    return ChargeStatus.CHARGED if existing.kind == "charge" else ChargeStatus.DECLINED

                updated = connection.execute(
                    text(
                        "UPDATE accounts SET balance = balance - :amount "
                        "WHERE guest_email = :guest_email AND NOT closed AND balance >= :amount "
                        "RETURNING balance"
                    ),
                    {"guest_email": guest_email, "amount": amount},
                ).first()
                if updated is None:
                    connection.execute(
                        text(
                            "INSERT INTO charges (request_id, reservation_id, guest_email, kind, amount) "
                            "VALUES (:request_id, :reservation_id, :guest_email, 'declined', 0)"
                        ),
                        {
                            "request_id": request_id,
                            "reservation_id": reservation_id,
                            "guest_email": guest_email,
                        },
                    )
                    return ChargeStatus.DECLINED

                connection.execute(
                    text(
                        "INSERT INTO charges (request_id, reservation_id, guest_email, kind, amount) "
                        "VALUES (:request_id, :reservation_id, :guest_email, 'charge', :amount)"
                    ),
                    {
                        "request_id": request_id,
                        "reservation_id": reservation_id,
                        "guest_email": guest_email,
                        "amount": amount,
                    },
                )
                return ChargeStatus.CHARGED
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == UNIQUE_VIOLATION:
                return self.charge(request_id, reservation_id, guest_email, amount)
            raise
        except OperationalError as error:
            if _unreachable(error):
                return ChargeStatus.UNAVAILABLE
            raise

    def refund(
        self,
        request_id: str,
        charge_request: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> RefundStatus:
        try:
            with self._engine.begin() as connection:
                existing = connection.execute(
                    text("SELECT kind FROM charges WHERE request_id = :request_id"),
                    {"request_id": request_id},
                ).first()
                if existing is not None:
                    return RefundStatus.REFUNDED

                original = connection.execute(
                    text("SELECT kind FROM charges WHERE request_id = :charge_request"),
                    {"charge_request": charge_request},
                ).first()
                if original is None or original.kind != "charge":
                    connection.execute(
                        text(
                            "INSERT INTO charges (request_id, reservation_id, guest_email, kind, amount) "
                            "VALUES (:request_id, :reservation_id, :guest_email, 'void', 0)"
                        ),
                        {
                            "request_id": request_id,
                            "reservation_id": reservation_id,
                            "guest_email": guest_email,
                        },
                    )
                    return RefundStatus.REFUNDED

                updated = connection.execute(
                    text(
                        "UPDATE accounts SET balance = balance + :amount "
                        "WHERE guest_email = :guest_email AND NOT closed "
                        "RETURNING balance"
                    ),
                    {"guest_email": guest_email, "amount": amount},
                ).first()
                if updated is None:
                    raise RefundRefused(f"refund {request_id} refused: the card is closed")

                connection.execute(
                    text(
                        "INSERT INTO charges (request_id, reservation_id, guest_email, kind, amount) "
                        "VALUES (:request_id, :reservation_id, :guest_email, 'refund', :amount)"
                    ),
                    {
                        "request_id": request_id,
                        "reservation_id": reservation_id,
                        "guest_email": guest_email,
                        "amount": amount,
                    },
                )
                return RefundStatus.REFUNDED
        except RefundRefused:
            return RefundStatus.REFUSED
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == UNIQUE_VIOLATION:
                return self.refund(request_id, charge_request, reservation_id, guest_email, amount)
            raise
        except OperationalError as error:
            if _unreachable(error):
                return RefundStatus.UNAVAILABLE
            raise


def _unreachable(error: OperationalError) -> bool:
    sqlstate = getattr(error.orig, "sqlstate", None)
    return sqlstate is None or str(sqlstate)[:2] in UNREACHABLE_CLASSES
