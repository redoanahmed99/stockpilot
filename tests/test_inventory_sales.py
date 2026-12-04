"""Inventory and sales/invoicing service tests."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.events import SALE_COMPLETED, STOCK_LOW, EventBus
from app.models import Invoice, StockMovement
from app.services.errors import (
    InsufficientStock,
    NotFound,
    ValidationError,
)
from app.services.inventory_service import InventoryService
from app.services.sales_service import SaleLineInput, SalesService


class TestInventory:
    def test_receive_stock(self, seeded, db):
        service = InventoryService(db)
        product = seeded["product"]
        movement = service.receive_stock(
            product.id, 10, supplier_id=seeded["supplier"].id, note="delivery", user_id=1
        )
        assert product.stock_qty == 60
        assert movement.quantity_delta == 10
        assert movement.movement_type == "receive"
        assert movement.reference == f"SUP-{seeded['supplier'].id}"

    def test_receive_requires_positive_quantity(self, seeded, db):
        with pytest.raises(ValidationError):
            InventoryService(db).receive_stock(seeded["product"].id, 0)

    def test_receive_missing_product(self, db):
        with pytest.raises(NotFound):
            InventoryService(db).receive_stock(999, 1)

    def test_adjust_stock(self, seeded, db):
        service = InventoryService(db)
        product = seeded["product"]
        movement = service.adjust_stock(product.id, 40, reason="recount", user_id=1)
        assert product.stock_qty == 40
        assert movement.quantity_delta == -10
        assert movement.movement_type == "adjust"
        assert movement.reason == "recount"

    def test_adjust_rejects_negative(self, seeded, db):
        with pytest.raises(ValidationError):
            InventoryService(db).adjust_stock(seeded["product"].id, -1)

    def test_adjust_rejects_unchanged(self, seeded, db):
        with pytest.raises(ValidationError):
            InventoryService(db).adjust_stock(seeded["product"].id, 50)

    def test_adjust_missing_product(self, db):
        with pytest.raises(NotFound):
            InventoryService(db).adjust_stock(999, 5)

    def test_adjust_emits_low_stock_event(self, seeded, db):
        bus = EventBus()
        events = []
        bus.subscribe(STOCK_LOW, events.append)
        InventoryService(db, bus=bus).adjust_stock(seeded["product"].id, 4, "shrink")
        assert events and events[0].payload["product_name"] == "Widget"

    def test_recent_movements(self, seeded, db):
        service = InventoryService(db)
        service.receive_stock(seeded["product"].id, 2)
        assert service.recent_movements()[0].quantity_delta == 2


class TestSales:
    def test_invoice_totals_with_default_tax(self, seeded, db):
        invoice = SalesService(db).create_invoice(
            seeded["customer"].id,
            [SaleLineInput(seeded["product"].id, 2)],
            user_id=1,
        )
        assert invoice.subtotal_cents == 20_000
        assert invoice.discount_cents == 0
        assert invoice.tax_cents == 1_000  # 5% VAT
        assert invoice.total_cents == 21_000
        assert invoice.status == "unpaid"
        assert len(invoice.items) == 1
        assert seeded["product"].stock_qty == 48

    def test_percentage_discount(self, seeded, db):
        invoice = SalesService(db).create_invoice(
            seeded["customer"].id,
            [SaleLineInput(seeded["product"].id, 2)],
            discount_kind="percentage",
            discount_value=10,
        )
        assert invoice.discount_cents == 2_000
        assert invoice.tax_cents == 900
        assert invoice.total_cents == 18_900

    def test_flat_discount(self, seeded, db):
        invoice = SalesService(db).create_invoice(
            seeded["customer"].id,
            [SaleLineInput(seeded["product"].id, 2)],
            discount_kind="flat",
            discount_value=5_000,  # cents
        )
        assert invoice.discount_cents == 5_000
        assert invoice.tax_cents == 750
        assert invoice.total_cents == 15_750

    def test_seasonal_discount(self, seeded, db):
        invoice = SalesService(db).create_invoice(
            seeded["customer"].id,
            [SaleLineInput(seeded["product"].id, 2)],
            discount_kind="seasonal",
            discount_value=7.5,
        )
        assert invoice.discount_cents == 1_500
        assert invoice.tax_cents == 925
        assert invoice.total_cents == 19_425

    def test_walk_in_customer_allowed(self, seeded, db):
        invoice = SalesService(db).create_invoice(
            None, [SaleLineInput(seeded["product"].id, 1)]
        )
        assert invoice.customer_id is None

    def test_insufficient_stock_rolls_back(self, seeded, db):
        product = seeded["product"]
        with pytest.raises(InsufficientStock):
            SalesService(db).create_invoice(
                seeded["customer"].id, [SaleLineInput(product.id, 51)]
            )
        assert product.stock_qty == 50
        assert db.scalars(select(Invoice)).all() == []

    def test_empty_items_rejected(self, seeded, db):
        with pytest.raises(ValidationError):
            SalesService(db).create_invoice(seeded["customer"].id, [])

    def test_inactive_product_rejected(self, seeded, db):
        product = seeded["product"]
        product.is_active = False
        db.commit()
        with pytest.raises(ValidationError):
            SalesService(db).create_invoice(
                seeded["customer"].id, [SaleLineInput(product.id, 1)]
            )

    def test_bad_discount_kind_rejected(self, seeded, db):
        with pytest.raises(ValidationError):
            SalesService(db).create_invoice(
                seeded["customer"].id,
                [SaleLineInput(seeded["product"].id, 1)],
                discount_kind="bogus",
            )

    def test_missing_customer_rejected(self, seeded, db):
        with pytest.raises(NotFound):
            SalesService(db).create_invoice(
                999, [SaleLineInput(seeded["product"].id, 1)]
            )

    def test_missing_product_rejected(self, seeded, db):
        with pytest.raises(NotFound):
            SalesService(db).create_invoice(
                seeded["customer"].id, [SaleLineInput(999, 1)]
            )

    def test_zero_quantity_rejected(self, seeded, db):
        with pytest.raises(ValidationError):
            SalesService(db).create_invoice(
                seeded["customer"].id, [SaleLineInput(seeded["product"].id, 0)]
            )

    def test_mark_paid(self, seeded, db):
        service = SalesService(db)
        invoice = service.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )
        paid = service.mark_paid(invoice.id)
        assert paid.status == "paid"
        assert paid.paid_at is not None
        assert service.mark_paid(invoice.id).status == "paid"

    def test_void_restores_stock(self, seeded, db):
        service = SalesService(db)
        product = seeded["product"]
        invoice = service.create_invoice(
            seeded["customer"].id, [SaleLineInput(product.id, 5)]
        )
        assert product.stock_qty == 45
        voided = service.void_invoice(invoice.id, user_id=1)
        assert voided.status == "void"
        assert product.stock_qty == 50
        assert service.void_invoice(invoice.id).status == "void"

    def test_cannot_pay_void_invoice(self, seeded, db):
        service = SalesService(db)
        invoice = service.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )
        service.void_invoice(invoice.id)
        with pytest.raises(ValidationError):
            service.mark_paid(invoice.id)

    def test_publishes_sale_and_low_stock(self, seeded, db):
        bus = EventBus()
        sale_events = []
        low_events = []
        bus.subscribe(SALE_COMPLETED, sale_events.append)
        bus.subscribe(STOCK_LOW, low_events.append)

        SalesService(db, bus=bus).create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["low"].id, 3)]
        )

        assert len(sale_events) == 1
        assert sale_events[0].payload["number"].startswith("INV-")
        assert low_events and low_events[0].payload["product_name"] == "Gadget"

    def test_records_sale_movement(self, seeded, db):
        SalesService(db).create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 2)]
        )
        movement = db.scalars(
            select(StockMovement).where(StockMovement.movement_type == "sale")
        ).one()
        assert movement.quantity_delta == -2

    def test_invoice_numbers_increment(self, seeded, db):
        service = SalesService(db)
        first = service.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )
        second = service.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )
        assert first.number.endswith("0001")
        assert second.number.endswith("0002")
        assert first.number != second.number

    def test_get_missing_invoice(self, db):
        with pytest.raises(NotFound):
            SalesService(db).get_invoice(999)
