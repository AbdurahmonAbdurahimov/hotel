"""Payments: charging and refunding a guest's deposit through a card company we do not control."""
from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Protocol


class ChargeStatus(Enum):
    CHARGED = "Charged"
    DECLINED = "Declined"
    UNAVAILABLE = "Unavailable"


class RefundStatus(Enum):
    REFUNDED = "Refunded"
    REFUSED = "Refused"
    UNAVAILABLE = "Unavailable"


class CardCompany(Protocol):
    """Public contract for taking and returning a deposit. Every call is idempotent by request_id."""

    def charge(
        self,
        request_id: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> ChargeStatus: ...

    def refund(
        self,
        request_id: str,
        charge_request: str,
        reservation_id: str,
        guest_email: str,
        amount: Decimal,
    ) -> RefundStatus: ...


__all__ = ["CardCompany", "ChargeStatus", "RefundStatus"]
