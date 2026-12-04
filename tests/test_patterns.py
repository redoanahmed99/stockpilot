"""Factory pattern and Observer (event bus) tests."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.db import Database
from app.events import SALE_COMPLETED, STOCK_LOW, Event, EventBus
from app.models import Notification
from app.observers import build_low_stock_handler, build_sale_logger
from app.patterns.factory import DocumentFactory


class TestDocumentFactory:
    def test_line_item_uses_product_price(self):
        product = SimpleNamespace(id=1, name="Widget", price_cents=2500)
        draft = DocumentFactory.make_line_item(product, 3)
        assert draft.product_id == 1
        assert draft.description == "Widget"
        assert draft.unit_price_cents == 2500
        assert draft.quantity == 3
        assert draft.line_total_cents == 7500

    def test_line_item_accepts_price_override(self):
        product = SimpleNamespace(id=2, name="Gadget", price_cents=1000)
        draft = DocumentFactory.make_line_item(product, 2, unit_price_cents=1200)
        assert draft.line_total_cents == 2400

    def test_rejects_non_positive_quantity(self):
        product = SimpleNamespace(id=1, name="Widget", price_cents=100)
        with pytest.raises(ValueError):
            DocumentFactory.make_line_item(product, 0)

    def test_rejects_negative_price(self):
        product = SimpleNamespace(id=1, name="Widget", price_cents=100)
        with pytest.raises(ValueError):
            DocumentFactory.make_line_item(product, 1, unit_price_cents=-5)

    def test_make_invoice_shell(self):
        invoice = DocumentFactory.make_invoice("INV-2026-0001", 4, 9, "percentage", 10)
        assert invoice.number == "INV-2026-0001"
        assert invoice.customer_id == 4
        assert invoice.created_by_id == 9
        assert invoice.discount_kind == "percentage"

    def test_make_stock_movement(self):
        movement = DocumentFactory.make_stock_movement(
            product_id=3, quantity_delta=-2, movement_type="sale", reason="sale", reference="INV-1"
        )
        assert movement.product_id == 3
        assert movement.quantity_delta == -2
        assert movement.movement_type == "sale"


class TestEventBus:
    def test_publish_and_subscribe(self):
        bus = EventBus()
        seen = []

        def handler(event):
            seen.append(event)

        bus.subscribe("demo", handler)
        bus.subscribe("demo", handler)  # duplicate ignored
        assert bus.subscriber_count("demo") == 1

        event = bus.emit("demo", value=42)
        assert seen == [event]
        assert seen[0].payload["value"] == 42

    def test_unsubscribe(self):
        bus = EventBus()
        seen = []

        def handler(event):
            seen.append(event)

        bus.subscribe("demo", handler)
        bus.unsubscribe("demo", handler)
        bus.emit("demo")
        assert seen == []
        assert bus.subscriber_count("demo") == 0

    def test_publish_dataclass_event(self):
        bus = EventBus()
        seen = []
        bus.subscribe("x", seen.append)
        bus.publish(Event(name="x", payload={"a": 1}))
        assert len(seen) == 1

    def test_singleton_and_reset(self):
        first = EventBus.instance()
        assert EventBus.instance() is first
        EventBus.reset()
        second = EventBus.instance()
        assert second is not first


class TestObservers:
    def test_low_stock_handler_persists_notification(self, db):
        handler = build_low_stock_handler(lambda: Database.instance().session())
        bus = EventBus()
        bus.subscribe(STOCK_LOW, handler)

        bus.emit(
            STOCK_LOW,
            product_name="Widget",
            stock_qty=1,
            reorder_level=5,
        )

        db.expire_all()
        notes = db.scalars(select(Notification)).all()
        assert len(notes) == 1
        assert "Widget" in notes[0].message
        assert notes[0].level == "warning"

    def test_sale_logger_is_callable(self, caplog):
        caplog.set_level("INFO", logger="stockpilot.events")
        handler = build_sale_logger()
        handler(
            Event(
                name=SALE_COMPLETED,
                payload={"number": "INV-1", "item_count": 2, "total_cents": 500},
            )
        )
        assert "INV-1" in caplog.text
