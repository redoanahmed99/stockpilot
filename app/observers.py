"""Event listener factories (the 'observers' from the Observer pattern)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from sqlalchemy.orm import Session

from .events import Event
from .models import Notification

logger = logging.getLogger("stockpilot.events")


def build_low_stock_handler(session_factory: Callable[[], Session]):
    """Create a handler that persists a notification whenever stock runs low."""

    def handle(event: Event) -> None:
        payload = event.payload
        message = (
            f"Low stock: {payload.get('product_name', 'A product')} has "
            f"{payload.get('stock_qty', 0)} left "
            f"(reorder at {payload.get('reorder_level', 0)})."
        )
        session = session_factory()
        try:
            session.add(Notification(message=message, level="warning"))
            session.commit()
        finally:
            session.close()

    return handle


def build_sale_logger() -> Callable[[Event], None]:
    def handle(event: Event) -> None:
        payload = event.payload
        logger.info(
            "Sale %s completed: %s items, total %s cents",
            payload.get("number"),
            payload.get("item_count"),
            payload.get("total_cents"),
        )

    return handle
