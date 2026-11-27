"""IPaymentGateway and its adapters (class diagram V3, NFR-031).

SimulatedGateway is the development/test gateway (TBD resolution in the plan): it never contacts a bank and is
labelled "Test mode" in the UI. Card 4000 0000 0000 0002 is declined; any other number that passes the Luhn
check is approved. Card details exist only in memory for the duration of the call and are never logged or stored
(NFR-011). A real provider is added by writing another class with the same two methods.
"""
import secrets
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class CardDetails:
    holder: str
    number: str
    exp_month: int
    exp_year: int
    cvc: str

    def __repr__(self):                       # never leak the number into logs or tracebacks
        return f"CardDetails(holder={self.holder!r}, number=****{self.number[-4:]})"

    __str__ = __repr__


@dataclass(frozen=True)
class AuthResult:
    approved: bool
    transaction_ref: str | None
    message: str = ""


class IPaymentGateway(Protocol):
    def authorize(self, amount: Decimal, card: CardDetails, reference: str) -> AuthResult: ...

    def refund(self, transaction_ref: str, amount: Decimal | None = None) -> bool: ...


class SimulatedGateway:
    DECLINED = {"4000000000000002"}
    is_test_mode = True

    def __init__(self):
        self.transactions: dict[str, dict] = {}

    def authorize(self, amount, card, reference):
        if card.number in self.DECLINED:
            return AuthResult(False, None, "Payment declined by the card issuer.")
        ref = "SIM-" + secrets.token_hex(8).upper()
        self.transactions[ref] = {"amount": Decimal(amount), "reference": reference, "refunded": False,
                                  "last4": card.number[-4:]}
        return AuthResult(True, ref)

    def refund(self, transaction_ref, amount=None):
        tx = self.transactions.get(transaction_ref)
        if tx is None:
            return False
        tx["refunded"] = True
        return True
