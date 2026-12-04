"""Sales and invoicing business logic.

This is the core transaction: validate stock, price the basket with a Strategy,
compute tax, persist the invoice, move stock, then publish domain events.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from .. import config
from ..events import SALE_COMPLETED, STOCK_LOW, EventBus
from ..models import (
    DISCOUNT_KINDS,
    DISCOUNT_NONE,
    MOVEMENT_SALE,
    STATUS_PAID,
    STATUS_VOID,
    Invoice,
    InvoiceItem,
    Product,
    utcnow,
)
from ..patterns.factory import DocumentFactory, LineItemDraft
from ..patterns.repositories import (
    CustomerRepository,
    InvoiceRepository,
    ProductRepository,
    SettingRepository,
    StockMovementRepository,
)
from ..patterns.strategies import get_discount_strategy, percent_of_cents
from .errors import InsufficientStock, NotFound, ValidationError


@dataclass
class SaleLineInput:
    product_id: int
    quantity: int


class SalesService:
    def __init__(self, db: Session, bus: EventBus | None = None) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.customers = CustomerRepository(db)
        self.invoices = InvoiceRepository(db)
        self.movements = StockMovementRepository(db)
        self.settings = SettingRepository(db)
        self.factory = DocumentFactory()
        self.bus = bus or EventBus.instance()

    def list_invoices(self, limit: int | None = None) -> list[Invoice]:
        if limit is None:
            return self.invoices.list_all()
        return self.invoices.list_recent(limit)

    def get_invoice(self, invoice_id: int) -> Invoice:
        invoice = self.invoices.get(invoice_id)
        if invoice is None:
            raise NotFound("Invoice not found")
        return invoice

    def create_invoice(
        self,
        customer_id: int | None,
        items: list[SaleLineInput],
        discount_kind: str = DISCOUNT_NONE,
        discount_value: float = 0.0,
        user_id: int | None = None,
    ) -> Invoice:
        if not items:
            raise ValidationError("Add at least one item to the invoice")
        if discount_kind not in DISCOUNT_KINDS:
            raise ValidationError(f"Unknown discount kind: {discount_kind}")
        if customer_id:
            if self.customers.get(customer_id) is None:
                raise NotFound("Customer not found")

        priced: list[tuple[Product, LineItemDraft]] = []
        for line in items:
            quantity = int(line.quantity)
            if quantity <= 0:
                raise ValidationError("Every quantity must be greater than zero")
            product = self.products.get(int(line.product_id))
            if product is None:
                raise NotFound("One of the selected products no longer exists")
            if not product.is_active:
                raise ValidationError(f"{product.name} is inactive and cannot be sold")
            if product.stock_qty < quantity:
                raise InsufficientStock(product.name, product.stock_qty, quantity)
            priced.append((product, self.factory.make_line_item(product, quantity)))

        subtotal_cents = sum(draft.line_total_cents for _, draft in priced)
        strategy = get_discount_strategy(discount_kind, discount_value)
        discount_cents = min(subtotal_cents, strategy.discount_cents(subtotal_cents))
        taxable_cents = subtotal_cents - discount_cents
        tax_rate = self.settings.get_float("tax_rate", config.DEFAULT_TAX_RATE)
        tax_cents = percent_of_cents(taxable_cents, tax_rate)
        total_cents = taxable_cents + tax_cents

        invoice = self.factory.make_invoice(
            number=self.invoices.next_number(),
            customer_id=customer_id or None,
            created_by_id=user_id,
            discount_kind=discount_kind,
            discount_value=float(discount_value),
        )
        invoice.subtotal_cents = subtotal_cents
        invoice.discount_cents = discount_cents
        invoice.tax_cents = tax_cents
        invoice.total_cents = total_cents
        self.invoices.add(invoice)

        for product, draft in priced:
            invoice.items.append(
                InvoiceItem(
                    product_id=draft.product_id,
                    description=draft.description,
                    unit_price_cents=draft.unit_price_cents,
                    quantity=draft.quantity,
                    line_total_cents=draft.line_total_cents,
                )
            )
            product.stock_qty -= draft.quantity
            self.movements.add(
                self.factory.make_stock_movement(
                    product_id=draft.product_id,
                    quantity_delta=-draft.quantity,
                    movement_type=MOVEMENT_SALE,
                    reason=f"Sale {invoice.number}",
                    reference=invoice.number,
                    created_by_id=user_id,
                )
            )

        self.db.commit()

        self.bus.emit(
            SALE_COMPLETED,
            invoice_id=invoice.id,
            number=invoice.number,
            total_cents=total_cents,
            item_count=len(priced),
        )
        self._emit_low_stock_for(priced)
        return invoice

    def mark_paid(self, invoice_id: int) -> Invoice:
        invoice = self.get_invoice(invoice_id)
        if invoice.status == STATUS_VOID:
            raise ValidationError("A void invoice cannot be paid")
        if invoice.status != STATUS_PAID:
            invoice.status = STATUS_PAID
            invoice.paid_at = utcnow()
            self.db.commit()
        return invoice

    def void_invoice(self, invoice_id: int, user_id: int | None = None) -> Invoice:
        invoice = self.get_invoice(invoice_id)
        if invoice.status == STATUS_VOID:
            return invoice
        for item in invoice.items:
            if item.product is None:
                continue
            item.product.stock_qty += item.quantity
            self.movements.add(
                self.factory.make_stock_movement(
                    product_id=item.product.id,
                    quantity_delta=item.quantity,
                    movement_type="void",
                    reason=f"Void {invoice.number}",
                    reference=invoice.number,
                    created_by_id=user_id,
                )
            )
        invoice.status = STATUS_VOID
        self.db.commit()
        return invoice

    def _emit_low_stock_for(self, priced: list[tuple[Product, LineItemDraft]]) -> None:
        seen: set[int] = set()
        for product, _ in priced:
            if product.id in seen:
                continue
            seen.add(product.id)
            if product.is_low_stock:
                self.bus.emit(
                    STOCK_LOW,
                    product_id=product.id,
                    product_name=product.name,
                    stock_qty=product.stock_qty,
                    reorder_level=product.reorder_level,
                )
