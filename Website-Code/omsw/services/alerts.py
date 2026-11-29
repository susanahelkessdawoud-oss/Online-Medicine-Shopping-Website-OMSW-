"""Observer pattern for stock levels (class diagram V3: Inventory -> IStockObserver -> StockAlertService).

InventoryService notifies every registered observer after each stock change. StockAlertService keeps at most one
open low-stock alert per product (FR-072), e-mails the admin when it opens one (FR-080) and resolves it when the
stock rises above the reorder level (FR-070).
"""
from typing import Protocol

from flask import current_app

from .. import clock
from ..db import get_db
from . import notifications


class IStockObserver(Protocol):
    def on_stock_changed(self, conn, product_id: int) -> None: ...


class StockAlertService:
    def on_stock_changed(self, conn, product_id):
        row = conn.execute(
            "SELECT p.name, i.quantity_in_stock, i.reorder_level, "
            " (SELECT alert_id FROM stock_alerts a WHERE a.product_id = p.product_id AND a.is_resolved = 0) AS open_alert"
            " FROM products p JOIN inventory i USING(product_id) WHERE p.product_id = ?", (product_id,)).fetchone()
        if row is None:
            return
        qty, level = row["quantity_in_stock"], row["reorder_level"]
        if qty <= level and row["open_alert"] is None:
            conn.execute("INSERT INTO stock_alerts (product_id, qty_at_alert, created_at) VALUES (?, ?, ?)",
                         (product_id, qty, clock.iso(clock.now())))
            notifications.send_after_commit("low_stock", current_app.config["ADMIN_EMAIL"],
                                            f"Low stock: {row['name']}", name=row["name"], qty=qty, level=level,
                                            product_id=product_id)
        elif qty > level and row["open_alert"] is not None:
            conn.execute("UPDATE stock_alerts SET is_resolved = 1, resolved_at = ? WHERE alert_id = ?",
                         (clock.iso(clock.now()), row["open_alert"]))


def default_observers():
    return [StockAlertService()]


def check_low_stock(conn, product_id):
    for observer in default_observers():
        observer.on_stock_changed(conn or get_db(), product_id)
