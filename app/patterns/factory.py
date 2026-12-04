"""Document creation factory (Creational -> Factory pattern).

Every invoice, line item and stock movement is built through this factory so
construction rules live in exactly one place. Routes/services never call the
ORM classes directly for these documents.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..models import Invoice, Product, StockMovement


@dataclass(frozen=True)
class LineItemDraft:
    """Immutable, validated line item ready to become an InvoiceItem."""

    product_id: int
    description: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class DocumentFactory:
    """Central place that knows how to construct billing documents."""

    @staticmethod
    def make_line_item(
        product: Product,
        quantity: int,
        unit_price_cents: int | None = None,
    ) -> LineItemDraft:
        if quantity <= 0:
            raise ValueError("Quantity must be positive")
        price = product.price_cents if unit_price_cents is None else int(unit_price_cents)
        if price < 0:
            raise ValueError("Unit price cannot be negative")
        return LineItemDraft(
            product_id=product.id,
            description=product.name,
            unit_price_cents=price,
            quantity=quantity,
            line_total_cents=price * quantity,
        )

    @staticmethod
    def make_invoice(
        number: str,
        customer_id: int | None,
        created_by_id: int | None,
        discount_kind: str,
        discount_value: float,
    ) -> Invoice:
        return Invoice(
            number=number,
            customer_id=customer_id,
            created_by_id=created_by_id,
            discount_kind=discount_kind,
            discount_value=discount_value,
        )

    @staticmethod
    def make_stock_movement(
        product_id: int,
        quantity_delta: int,
        movement_type: str,
        reason: str = "",
        note: str = "",
        reference: str = "",
        created_by_id: int | None = None,
    ) -> StockMovement:
        return StockMovement(
            product_id=product_id,
            quantity_delta=quantity_delta,
            movement_type=movement_type,
            reason=reason,
            note=note,
            reference=reference,
            created_by_id=created_by_id,
        )
