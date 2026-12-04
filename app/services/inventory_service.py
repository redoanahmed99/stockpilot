"""Inventory operations: receiving stock and manual adjustments."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..events import STOCK_CHANGED, STOCK_LOW, EventBus
from ..models import MOVEMENT_ADJUST, MOVEMENT_RECEIVE, StockMovement
from ..patterns.factory import DocumentFactory
from ..patterns.repositories import ProductRepository, StockMovementRepository
from .errors import NotFound, ValidationError


class InventoryService:
    def __init__(self, db: Session, bus: EventBus | None = None) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.movements = StockMovementRepository(db)
        self.factory = DocumentFactory()
        self.bus = bus or EventBus.instance()

    def receive_stock(
        self,
        product_id: int,
        quantity: int,
        supplier_id: int | None = None,
        note: str = "",
        user_id: int | None = None,
    ) -> StockMovement:
        if quantity <= 0:
            raise ValidationError("Received quantity must be greater than zero")
        product = self.products.get(product_id)
        if product is None:
            raise NotFound("Product not found")

        product.stock_qty += quantity
        if supplier_id:
            product.supplier_id = supplier_id

        movement = self.factory.make_stock_movement(
            product_id=product.id,
            quantity_delta=quantity,
            movement_type=MOVEMENT_RECEIVE,
            reason="Stock received",
            note=note,
            reference=f"SUP-{supplier_id}" if supplier_id else "",
            created_by_id=user_id,
        )
        self.movements.add(movement)
        self.db.commit()

        self.bus.emit(
            STOCK_CHANGED,
            product_id=product.id,
            product_name=product.name,
            stock_qty=product.stock_qty,
            delta=quantity,
        )
        return movement

    def adjust_stock(
        self,
        product_id: int,
        new_quantity: int,
        reason: str = "",
        user_id: int | None = None,
    ) -> StockMovement:
        if new_quantity < 0:
            raise ValidationError("Stock cannot be negative")
        product = self.products.get(product_id)
        if product is None:
            raise NotFound("Product not found")

        delta = new_quantity - product.stock_qty
        if delta == 0:
            raise ValidationError("New quantity is unchanged")

        product.stock_qty = new_quantity
        movement = self.factory.make_stock_movement(
            product_id=product.id,
            quantity_delta=delta,
            movement_type=MOVEMENT_ADJUST,
            reason=reason.strip() or "Manual adjustment",
            created_by_id=user_id,
        )
        self.movements.add(movement)
        self.db.commit()

        self.bus.emit(
            STOCK_CHANGED,
            product_id=product.id,
            product_name=product.name,
            stock_qty=product.stock_qty,
            delta=delta,
        )
        if product.is_low_stock:
            self._emit_low_stock(product)
        return movement

    def recent_movements(self, limit: int = 30) -> list[StockMovement]:
        return self.movements.recent(limit)

    def _emit_low_stock(self, product) -> None:
        self.bus.emit(
            STOCK_LOW,
            product_id=product.id,
            product_name=product.name,
            stock_qty=product.stock_qty,
            reorder_level=product.reorder_level,
        )
