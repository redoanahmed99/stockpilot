"""Reporting aggregation tests."""

from __future__ import annotations

from app.services.report_service import ReportService
from app.services.sales_service import SaleLineInput, SalesService


class TestReports:
    def test_summary_counts(self, seeded, db):
        summary = ReportService(db).summary()
        assert summary["invoice_count"] == 0
        assert summary["unpaid_count"] == 0
        assert summary["customer_count"] == 1
        assert summary["product_count"] == 2
        assert summary["low_stock_count"] == 1
        assert summary["revenue_cents"] == 0

    def test_revenue_only_counts_paid(self, seeded, db):
        sales = SalesService(db)
        paid = sales.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 2)]
        )
        sales.mark_paid(paid.id)
        sales.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )

        summary = ReportService(db).summary()
        assert summary["revenue_cents"] == paid.total_cents
        assert summary["invoice_count"] == 2
        assert summary["unpaid_count"] == 1

    def test_revenue_by_day(self, seeded, db):
        sales = SalesService(db)
        invoice = sales.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 2)]
        )
        sales.mark_paid(invoice.id)

        series = ReportService(db).revenue_by_day(14)
        assert len(series) == 14
        assert series[-1]["cents"] == invoice.total_cents
        assert series[0]["cents"] == 0

    def test_top_products(self, seeded, db):
        sales = SalesService(db)
        invoice = sales.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 3)]
        )
        sales.mark_paid(invoice.id)

        rows = ReportService(db).top_products()
        assert rows[0]["name"] == "Widget"
        assert rows[0]["quantity"] == 3
        assert rows[0]["revenue_cents"] == 30_000

    def test_sales_by_category(self, seeded, db):
        sales = SalesService(db)
        invoice = sales.create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 2)]
        )
        sales.mark_paid(invoice.id)

        rows = ReportService(db).sales_by_category()
        assert rows[0]["name"] == "Test Category"
        assert rows[0]["revenue_cents"] == 20_000

    def test_low_stock_products(self, seeded, db):
        names = [p.name for p in ReportService(db).low_stock_products()]
        assert names == ["Gadget"]

    def test_recent_invoices(self, seeded, db):
        SalesService(db).create_invoice(
            seeded["customer"].id, [SaleLineInput(seeded["product"].id, 1)]
        )
        assert len(ReportService(db).recent_invoices()) == 1
