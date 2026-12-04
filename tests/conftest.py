"""Shared pytest fixtures.

Every test gets a fresh in-memory SQLite database and a fresh Observer bus.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import config
from app.bootstrap import ensure_default_admin, ensure_default_settings
from app.db import Database, get_db
from app.events import EventBus
from app.main import create_app
from app.services.catalog_service import CatalogService
from app.services.customer_service import CustomerService


@pytest.fixture()
def db():
    database = Database.configure("sqlite://")
    database.create_all()
    session = database.session()
    ensure_default_settings(session)
    ensure_default_admin(session)
    EventBus.reset()
    try:
        yield session
    finally:
        session.close()
        database.drop_all()
        Database.reset()
        EventBus.reset()


@pytest.fixture()
def app(db):
    application = create_app()

    def override_get_db():
        yield db

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def seeded(db):
    catalog = CatalogService(db)
    category = catalog.create_category("Test Category")
    supplier = catalog.create_supplier("Test Supplier")
    widget = catalog.create_product(
        sku="SKU-1",
        name="Widget",
        price_cents=10_000,
        cost_cents=7_000,
        stock_qty=50,
        reorder_level=5,
        category_id=category.id,
        supplier_id=supplier.id,
    )
    gadget = catalog.create_product(
        sku="SKU-2",
        name="Gadget",
        price_cents=25_000,
        cost_cents=20_000,
        stock_qty=3,
        reorder_level=5,
        category_id=category.id,
        supplier_id=supplier.id,
    )
    customer = CustomerService(db).create_customer("Alice", "alice@example.com", "01700-000000")
    return {
        "product": widget,
        "low": gadget,
        "customer": customer,
        "category": category,
        "supplier": supplier,
    }


def login(client, email: str | None = None, password: str | None = None, follow: bool = False):
    return client.post(
        "/login",
        data={
            "email": email or config.DEFAULT_ADMIN_EMAIL,
            "password": password or config.DEFAULT_ADMIN_PASSWORD,
        },
        follow_redirects=follow,
    )
