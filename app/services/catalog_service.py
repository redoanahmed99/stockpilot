"""Product, category and supplier business logic."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import Category, Product, Supplier
from ..patterns.repositories import (
    CategoryRepository,
    ProductRepository,
    SupplierRepository,
)
from .errors import DuplicateSKU, NotFound, ValidationError


class CatalogService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.products = ProductRepository(db)
        self.categories = CategoryRepository(db)
        self.suppliers = SupplierRepository(db)

    # ------------------------------------------------------------------ products
    def list_products(
        self,
        term: str = "",
        include_inactive: bool = False,
        category_id: int | None = None,
    ) -> list[Product]:
        return self.products.search(term, include_inactive, category_id)

    def get_product(self, product_id: int) -> Product:
        product = self.products.get(product_id)
        if product is None:
            raise NotFound("Product not found")
        return product

    def create_product(
        self,
        sku: str,
        name: str,
        price_cents: int,
        cost_cents: int = 0,
        stock_qty: int = 0,
        reorder_level: int = 10,
        category_id: int | None = None,
        supplier_id: int | None = None,
    ) -> Product:
        sku = sku.strip()
        name = name.strip()
        self._validate(sku, name, price_cents, cost_cents, stock_qty, reorder_level)
        if self.products.find_by_sku(sku) is not None:
            raise DuplicateSKU(f"SKU {sku!r} already exists")

        product = Product(
            sku=sku,
            name=name,
            price_cents=price_cents,
            cost_cents=cost_cents,
            stock_qty=stock_qty,
            reorder_level=reorder_level,
            category_id=category_id,
            supplier_id=supplier_id,
        )
        self.products.add(product)
        self.db.commit()
        return product

    def update_product(self, product_id: int, **fields: Any) -> Product:
        product = self.get_product(product_id)
        sku = str(fields.get("sku", product.sku)).strip()
        name = str(fields.get("name", product.name)).strip()
        price_cents = int(fields.get("price_cents", product.price_cents))
        cost_cents = int(fields.get("cost_cents", product.cost_cents))
        stock_qty = int(fields.get("stock_qty", product.stock_qty))
        reorder_level = int(fields.get("reorder_level", product.reorder_level))
        category_id = fields.get("category_id", product.category_id)
        supplier_id = fields.get("supplier_id", product.supplier_id)

        self._validate(sku, name, price_cents, cost_cents, stock_qty, reorder_level)
        existing = self.products.find_by_sku(sku)
        if existing is not None and existing.id != product_id:
            raise DuplicateSKU(f"SKU {sku!r} already exists")

        product.sku = sku
        product.name = name
        product.price_cents = price_cents
        product.cost_cents = cost_cents
        product.stock_qty = stock_qty
        product.reorder_level = reorder_level
        product.category_id = category_id if category_id not in ("", 0) else None
        product.supplier_id = supplier_id if supplier_id not in ("", 0) else None
        self.db.commit()
        return product

    def set_product_active(self, product_id: int, active: bool) -> Product:
        product = self.get_product(product_id)
        product.is_active = active
        self.db.commit()
        return product

    def low_stock_products(self) -> list[Product]:
        return self.products.low_stock()

    @staticmethod
    def _validate(
        sku: str,
        name: str,
        price_cents: int,
        cost_cents: int,
        stock_qty: int,
        reorder_level: int,
    ) -> None:
        if not sku:
            raise ValidationError("SKU is required")
        if not name:
            raise ValidationError("Product name is required")
        if price_cents < 0:
            raise ValidationError("Price cannot be negative")
        if cost_cents < 0:
            raise ValidationError("Cost cannot be negative")
        if stock_qty < 0:
            raise ValidationError("Stock cannot be negative")
        if reorder_level < 0:
            raise ValidationError("Reorder level cannot be negative")

    # ---------------------------------------------------------------- categories
    def list_categories(self) -> list[Category]:
        return self.categories.ordered()

    def create_category(self, name: str, description: str = "") -> Category:
        name = name.strip()
        if not name:
            raise ValidationError("Category name is required")
        if self.categories.find_by_name(name) is not None:
            raise ValidationError("Category already exists")
        category = Category(name=name, description=description.strip())
        self.categories.add(category)
        self.db.commit()
        return category

    # ----------------------------------------------------------------- suppliers
    def list_suppliers(self) -> list[Supplier]:
        return self.suppliers.ordered()

    def create_supplier(
        self,
        name: str,
        contact_person: str = "",
        phone: str = "",
        email: str = "",
        address: str = "",
    ) -> Supplier:
        name = name.strip()
        if not name:
            raise ValidationError("Supplier name is required")
        supplier = Supplier(
            name=name,
            contact_person=contact_person.strip(),
            phone=phone.strip(),
            email=email.strip(),
            address=address.strip(),
        )
        self.suppliers.add(supplier)
        self.db.commit()
        return supplier
