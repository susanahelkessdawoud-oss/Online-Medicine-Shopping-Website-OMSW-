"""Jinja filters and helpers shared by all views (presentation only — no business rules)."""
from decimal import ROUND_HALF_UP, Decimal

from .services.catalog import availability


def money(value) -> str:
    d = Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{d:,.2f} EGP"


STATUS_LABELS = {
    "PENDING": ("Pending", "pending"), "AWAITING_RX": ("Awaiting prescription", "awaiting"),
    "CONFIRMED": ("Confirmed", "confirmed"), "SHIPPED": ("Shipped", "shipped"),
    "DELIVERED": ("Delivered", "delivered"), "CANCELLED": ("Cancelled", "cancelled"),
    "APPROVED": ("Approved", "confirmed"), "REJECTED": ("Rejected", "cancelled"),
    "PAID": ("Paid", "delivered"), "FAILED": ("Failed", "cancelled"), "REFUNDED": ("Refunded", "shipped"),
}


def status_badge(status):
    """Same label and colour for a status on every page (NFR-023)."""
    label, cls = STATUS_LABELS.get(status, (status.title(), "pending"))
    return {"label": label, "cls": cls}


def init_app(app):
    app.jinja_env.filters["money"] = money
    app.jinja_env.globals["availability"] = availability
    app.jinja_env.globals["status_badge"] = status_badge
