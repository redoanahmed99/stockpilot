"""Seed StockPilot with realistic demo data for the live demo.

Usage:
    python seed.py            # create schema + demo data (no-op if already seeded)
    python seed.py --reset    # drop everything first, then seed
"""

from __future__ import annotations

import argparse

from app.bootstrap import ensure_default_admin, ensure_default_settings
from app.config import DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD
from app.db import Database
from app.models import Category, Customer, Product, Supplier
from app.patterns.repositories import ProductRepository, UserRepository
from app.services.auth_service import AuthService
from app.services.sales_service import SaleLineInput, SalesService


def _product(
    sku: str,
    name: str,
    category: Category,
    supplier: Supplier,
    price: float,
    cost: float,
    stock: int,
    reorder: int = 10,
) -> Product:
    return Product(
        sku=sku,
        name=name,
        category=category,
        supplier=supplier,
        price_cents=int(round(price * 100)),
        cost_cents=int(round(cost * 100)),
        stock_qty=stock,
        reorder_level=reorder,
    )


def seed(reset: bool = False) -> None:
    database = Database.instance()
    if reset:
        database.drop_all()
    database.create_all()

    db = database.session()
    try:
        ensure_default_settings(db)
        ensure_default_admin(db)

        if ProductRepository(db).count() > 0:
            print("Database already contains products; nothing to seed.")
            print("Run `python seed.py --reset` to rebuild the demo data.")
            return

        if UserRepository(db).find_by_email("staff@stockpilot.local") is None:
            AuthService(db).create_user(
                name="Nadia (Store Staff)",
                email="staff@stockpilot.local",
                password="Staff@123",
                role="staff",
            )

        groceries = Category(name="Groceries", description="Staples and daily essentials")
        snacks = Category(name="Snacks", description="Chips, chocolate and biscuits")
        stationery = Category(name="Stationery", description="Office and school supplies")
        household = Category(name="Household", description="Cleaning and home care")
        electronics = Category(name="Electronics", description="Accessories and gadgets")
        db.add_all([groceries, snacks, stationery, household, electronics])

        acme = Supplier(
            name="Acme Wholesale",
            contact_person="Rahim Uddin",
            phone="01711-000111",
            email="sales@acme.example",
            address="12 Bazar Road, Dhaka",
        )
        fresh = Supplier(
            name="Fresh Foods Ltd.",
            contact_person="Salma Akter",
            phone="01711-000222",
            email="orders@freshfoods.example",
            address="45 Market Lane, Rajshahi",
        )
        gadget = Supplier(
            name="Gadget Hub",
            contact_person="Tanvir Hasan",
            phone="01711-000333",
            email="hello@gadgethub.example",
            address="9 Tech Avenue, Dhaka",
        )
        db.add_all([acme, fresh, gadget])
        db.flush()

        products = [
            _product("GRC-001", "Miniket Rice 5kg", groceries, fresh, 320, 280, 40, 10),
            _product("GRC-002", "Soybean Oil 1L", groceries, fresh, 165, 145, 30, 10),
            _product("GRC-003", "Powder Milk 500g", groceries, fresh, 480, 430, 18, 8),
            _product("GRC-004", "Green Tea (100 bags)", groceries, acme, 250, 210, 25, 10),
            _product("SNK-001", "Potato Chips 100g", snacks, acme, 50, 38, 60, 20),
            _product("SNK-002", "Chocolate Bar", snacks, acme, 80, 62, 45, 15),
            _product("SNK-003", "Biscuits Pack", snacks, acme, 40, 30, 80, 20),
            _product("STA-001", "A4 Paper Ream", stationery, acme, 420, 370, 15, 6),
            _product("STA-002", "Ballpoint Pen (Box)", stationery, acme, 120, 95, 35, 10),
            _product("STA-003", "Notebook 200 pages", stationery, acme, 90, 70, 50, 15),
            _product("HOU-001", "Detergent Powder 1kg", household, acme, 210, 175, 22, 10),
            _product("HOU-002", "Dishwashing Liquid", household, acme, 150, 120, 12, 15),
            _product("ELE-001", "USB-C Cable", electronics, gadget, 350, 260, 20, 8),
            _product("ELE-002", "Power Bank 10000mAh", electronics, gadget, 1850, 1500, 8, 10),
        ]
        db.add_all(products)

        customers = [
            Customer(name="Ayesha Siddiqua", email="ayesha@example.com", phone="01811-111111", address="House 4, Road 2, Rajshahi"),
            Customer(name="Imran Khan", email="imran@example.com", phone="01811-222222", address="Flat 3B, Green Tower, Dhaka"),
            Customer(name="Shila Rahman", email="shila@example.com", phone="01811-333333", address="22 College Road, Rajshahi"),
            Customer(name="Rafiq Store", email="rafiq.store@example.com", phone="01811-444444", address="New Market, Rajshahi"),
            Customer(name="Mim Akter", email="mim@example.com", phone="01811-555555", address="7 Lake View, Dhaka"),
            Customer(name="Campus Cafe", email="cafe@example.com", phone="01811-666666", address="RUET Campus, Rajshahi"),
        ]
        db.add_all(customers)
        db.commit()

        service = SalesService(db)
        by_sku = {product.sku: product.id for product in products}

        orders = [
            (customers[0].id, [("GRC-001", 1), ("GRC-002", 2)], "none", 0.0, True),
            (customers[1].id, [("SNK-001", 4), ("SNK-002", 2), ("SNK-003", 3)], "percentage", 10.0, True),
            (customers[2].id, [("STA-001", 1), ("STA-002", 1)], "flat", 5000.0, True),
            (customers[3].id, [("HOU-001", 3), ("HOU-002", 2)], "seasonal", 7.5, False),
            (customers[4].id, [("ELE-001", 1), ("ELE-002", 1)], "none", 0.0, True),
            (customers[5].id, [("GRC-003", 2), ("GRC-004", 1)], "percentage", 5.0, False),
        ]

        for customer_id, lines, kind, value, paid in orders:
            invoice = service.create_invoice(
                customer_id=customer_id,
                items=[
                    SaleLineInput(product_id=by_sku[sku], quantity=qty) for sku, qty in lines
                ],
                discount_kind=kind,
                discount_value=value,
                user_id=1,
            )
            if paid:
                service.mark_paid(invoice.id)

        print("Seed complete.")
        print(f"  Admin : {DEFAULT_ADMIN_EMAIL} / {DEFAULT_ADMIN_PASSWORD}")
        print("  Staff : staff@stockpilot.local / Staff@123")
        print("  Products: 14 | Customers: 6 | Invoices: 6")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed StockPilot demo data")
    parser.add_argument("--reset", action="store_true", help="Drop all tables before seeding")
    args = parser.parse_args()
    seed(reset=args.reset)
