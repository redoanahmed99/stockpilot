"""Reporting and dashboard aggregation."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import STATUS_PAID, Category, Invoice, InvoiceItem, Product
from ..patterns.repositories import (
    CustomerRepository,
    InvoiceRepository,
    ProductRepository,
)


class ReportService:
    """Server-side reporting boundary.

    Revenue, best-seller and low-stock figures are aggregated here rather than in
    the templates: the rules stay unit-testable (``tests/test_reports.py``) and are
    reused by both the HTML pages and the JSON API.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.invoices = InvoiceRepository(db)
        self.products = ProductRepository(db)
        self.customers = CustomerRepository(db)

    def summary(self) -> dict[str, int]:
        return {
            "revenue_cents": self.invoices.paid_total_cents(),
            "invoice_count": self.invoices.count(),
            "unpaid_count": self.invoices.count_by_status("unpaid"),
            "customer_count": self.customers.count(),
            "product_count": self.products.count(),
            "low_stock_count": len(self.products.low_stock()),
        }

    def revenue_by_day(self, days: int = 14) -> list[dict]:
        today = datetime.now(UTC).date()
        start = today - timedelta(days=days - 1)
        buckets: dict = defaultdict(int)
        for invoice in self.db.scalars(
            select(Invoice).where(Invoice.status == STATUS_PAID)
        ).all():
            when = invoice.paid_at or invoice.created_at
            if when is None:
                continue
            day = when.date()
            if day >= start:
                buckets[day] += invoice.total_cents

        series = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            series.append(
                {
                    "label": day.strftime("%d %b"),
                    "iso": day.isoformat(),
                    "cents": buckets.get(day, 0),
                }
            )
        return series

    def top_products(self, limit: int = 5) -> list[dict]:
        stmt = (
            select(
                Product.name,
                func.sum(InvoiceItem.quantity),
                func.sum(InvoiceItem.line_total_cents),
            )
            .select_from(InvoiceItem)
            .join(Invoice, InvoiceItem.invoice_id == Invoice.id)
            .join(Product, InvoiceItem.product_id == Product.id)
            .where(Invoice.status == STATUS_PAID)
            .group_by(Product.id)
            .order_by(func.sum(InvoiceItem.line_total_cents).desc())
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [
            {
                "name": row[0],
                "quantity": int(row[1] or 0),
                "revenue_cents": int(row[2] or 0),
            }
            for row in rows
        ]

    def sales_by_category(self) -> list[dict]:
        stmt = (
            select(
                Category.name,
                func.sum(InvoiceItem.line_total_cents),
            )
            .select_from(InvoiceItem)
            .join(Invoice, InvoiceItem.invoice_id == Invoice.id)
            .join(Product, InvoiceItem.product_id == Product.id)
            .outerjoin(Category, Product.category_id == Category.id)
            .where(Invoice.status == STATUS_PAID)
            .group_by(Category.name)
            .order_by(func.sum(InvoiceItem.line_total_cents).desc())
        )
        rows = self.db.execute(stmt).all()
        return [
            {
                "name": row[0] or "Uncategorized",
                "revenue_cents": int(row[1] or 0),
            }
            for row in rows
        ]

    def low_stock_products(self) -> list[Product]:
        return self.products.low_stock()

    def recent_invoices(self, limit: int = 8) -> list[Invoice]:
        return self.invoices.list_recent(limit)
