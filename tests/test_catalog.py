"""Catalog, category, supplier and customer service tests."""

from __future__ import annotations

import pytest

from app.services.catalog_service import CatalogService
from app.services.customer_service import CustomerService
from app.services.errors import DuplicateSKU, NotFound, ValidationError


class TestProducts:
    def test_create_product(self, db):
        service = CatalogService(db)
        product = service.create_product("SKU-9", "Cable", 35000, 26000, 20, 8)
        assert product.id is not None
        assert product.price_cents == 35000
        assert product.is_low_stock is False

    def test_duplicate_sku_rejected(self, db):
        service = CatalogService(db)
        service.create_product("SKU-9", "Cable", 100)
        with pytest.raises(DuplicateSKU):
            service.create_product("SKU-9", "Other cable", 100)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"sku": "", "name": "X", "price_cents": 100},
            {"sku": "S", "name": " ", "price_cents": 100},
            {"sku": "S", "name": "X", "price_cents": -1},
            {"sku": "S", "name": "X", "price_cents": 100, "cost_cents": -1},
            {"sku": "S", "name": "X", "price_cents": 100, "stock_qty": -1},
            {"sku": "S", "name": "X", "price_cents": 100, "reorder_level": -1},
        ],
    )
    def test_validation(self, db, kwargs):
        with pytest.raises(ValidationError):
            CatalogService(db).create_product(**kwargs)

    def test_update_product(self, db):
        service = CatalogService(db)
        product = service.create_product("SKU-9", "Cable", 100)
        updated = service.update_product(product.id, name="USB Cable", price_cents=200)
        assert updated.name == "USB Cable"
        assert updated.price_cents == 200

    def test_update_duplicate_sku_rejected(self, db):
        service = CatalogService(db)
        first = service.create_product("A", "A", 100)
        service.create_product("B", "B", 100)
        with pytest.raises(DuplicateSKU):
            service.update_product(first.id, sku="B")

    def test_update_missing_product(self, db):
        with pytest.raises(NotFound):
            CatalogService(db).update_product(999, name="X")

    def test_search_by_name_and_sku(self, seeded, db):
        service = CatalogService(db)
        products = service.list_products(term="wid")
        assert [p.name for p in products] == ["Widget"]
        assert service.list_products(term="SKU-2")[0].name == "Gadget"

    def test_low_stock_listing(self, seeded, db):
        products = CatalogService(db).low_stock_products()
        assert [p.name for p in products] == ["Gadget"]

    def test_deactivate_and_include_inactive(self, seeded, db):
        service = CatalogService(db)
        product = seeded["product"]
        service.set_product_active(product.id, False)
        assert [p.name for p in service.list_products()] == ["Gadget"]
        names = [p.name for p in service.list_products(include_inactive=True)]
        assert "Widget" in names
        service.set_product_active(product.id, True)
        assert service.get_product(product.id).is_active is True

    def test_get_missing(self, db):
        with pytest.raises(NotFound):
            CatalogService(db).get_product(404)


class TestCategoriesAndSuppliers:
    def test_create_category(self, db):
        category = CatalogService(db).create_category("Drinks", "Cold drinks")
        assert category.name == "Drinks"

    def test_duplicate_category(self, db):
        service = CatalogService(db)
        service.create_category("Drinks")
        with pytest.raises(ValidationError):
            service.create_category("Drinks")

    def test_blank_category(self, db):
        with pytest.raises(ValidationError):
            CatalogService(db).create_category("  ")

    def test_create_supplier(self, db):
        supplier = CatalogService(db).create_supplier("Acme", "Rahim", "017", "a@b.com")
        assert supplier.name == "Acme"

    def test_blank_supplier(self, db):
        with pytest.raises(ValidationError):
            CatalogService(db).create_supplier("   ")


class TestCustomers:
    def test_create_customer(self, db):
        customer = CustomerService(db).create_customer("Alice", "a@b.com", "017")
        assert customer.id is not None

    def test_blank_customer(self, db):
        with pytest.raises(ValidationError):
            CustomerService(db).create_customer("  ")

    def test_search_customers(self, seeded, db):
        service = CustomerService(db)
        assert [c.name for c in service.list_customers("ali")] == ["Alice"]
        assert service.list_customers("zzz") == []

    def test_update_customer(self, seeded, db):
        service = CustomerService(db)
        customer = seeded["customer"]
        updated = service.update_customer(customer.id, name="Alice Cooper", phone="018")
        assert updated.name == "Alice Cooper"
        assert updated.phone == "018"

    def test_update_blank_name(self, seeded, db):
        with pytest.raises(ValidationError):
            CustomerService(db).update_customer(seeded["customer"].id, name="  ")

    def test_get_missing(self, db):
        with pytest.raises(NotFound):
            CustomerService(db).get_customer(404)
