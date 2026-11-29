"""Pure business rules with no I/O, so they can be unit-tested directly."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Bill:
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal

    @property
    def free_delivery(self) -> bool:
        return self.subtotal > 0 and self.delivery_fee == 0


def bill(lines, delivery_fee, free_threshold) -> Bill:
    """FR-031..FR-033, BR-3. lines: iterable of (unit_price, quantity)."""
    subtotal = money(sum((money(price) * qty for price, qty in lines), Decimal("0")))
    if subtotal == 0:
        fee = Decimal("0.00")
    elif subtotal >= money(free_threshold):
        fee = Decimal("0.00")
    else:
        fee = money(delivery_fee)
    return Bill(subtotal, fee, money(subtotal + fee))


# ---- order life-cycle (SM-01, FR-041, FR-056, FR-059, FR-063, BR-1, BR-2) ----------------------
ADMIN_TRANSITIONS = {"PENDING": "CONFIRMED", "CONFIRMED": "SHIPPED", "SHIPPED": "DELIVERED"}
CANCELLABLE = {"PENDING", "AWAITING_RX", "CONFIRMED"}
OPEN = {"PENDING", "AWAITING_RX", "CONFIRMED", "SHIPPED"}


def allowed_next(status: str):
    """The only status the admin may set by hand. AWAITING_RX leaves only through prescription review."""
    return ADMIN_TRANSITIONS.get(status)


def can_cancel(status: str) -> bool:
    return status in CANCELLABLE


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number]
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0
