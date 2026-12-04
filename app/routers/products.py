"""Product, category and supplier routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_admin, require_user
from ..services.catalog_service import CatalogService
from ..services.errors import DomainError
from ..templating import templates
from ..utils import cents_to_input, parse_int, parse_money_to_cents

router = APIRouter()


def _form_context(
    request: Request,
    user: User,
    db: Session,
    product=None,
    error: str | None = None,
    form: dict | None = None,
    status_code: int = 200,
):
    catalog = CatalogService(db)
    return templates.TemplateResponse(
        "products/form.html",
        {
            "request": request,
            "user": user,
            "product": product,
            "categories": catalog.list_categories(),
            "suppliers": catalog.list_suppliers(),
            "error": error,
            "form": form or {},
        },
        status_code=status_code,
    )


@router.get("/products")
def product_list(
    request: Request,
    q: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    return templates.TemplateResponse(
        "products/list.html",
        {
            "request": request,
            "user": user,
            "products": catalog.list_products(term=q, include_inactive=True),
            "categories": catalog.list_categories(),
            "suppliers": catalog.list_suppliers(),
            "term": q,
        },
    )


@router.get("/products/new")
def product_new(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return _form_context(request, user, db)


@router.post("/products")
def product_create(
    request: Request,
    sku: str = Form(""),
    name: str = Form(""),
    price: str = Form("0"),
    cost: str = Form("0"),
    stock_qty: str = Form("0"),
    reorder_level: str = Form("10"),
    category_id: str = Form(""),
    supplier_id: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    form = {
        "sku": sku,
        "name": name,
        "price": price,
        "cost": cost,
        "stock_qty": stock_qty,
        "reorder_level": reorder_level,
        "category_id": category_id,
        "supplier_id": supplier_id,
    }
    try:
        CatalogService(db).create_product(
            sku=sku,
            name=name,
            price_cents=parse_money_to_cents(price),
            cost_cents=parse_money_to_cents(cost),
            stock_qty=parse_int(stock_qty),
            reorder_level=parse_int(reorder_level, 10),
            category_id=parse_int(category_id) or None,
            supplier_id=parse_int(supplier_id) or None,
        )
    except (DomainError, ValueError) as exc:
        return _form_context(request, user, db, error=str(exc), form=form, status_code=400)
    return RedirectResponse("/products?ok=Product+created", status_code=303)


@router.get("/products/{product_id}/edit")
def product_edit(
    product_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    try:
        product = catalog.get_product(product_id)
    except DomainError:
        return RedirectResponse("/products?err=Product+not+found", status_code=303)
    form = {
        "sku": product.sku,
        "name": product.name,
        "price": cents_to_input(product.price_cents),
        "cost": cents_to_input(product.cost_cents),
        "stock_qty": product.stock_qty,
        "reorder_level": product.reorder_level,
        "category_id": product.category_id or "",
        "supplier_id": product.supplier_id or "",
    }
    return _form_context(request, user, db, product=product, form=form)


@router.post("/products/{product_id}")
def product_update(
    product_id: int,
    request: Request,
    sku: str = Form(""),
    name: str = Form(""),
    price: str = Form("0"),
    cost: str = Form("0"),
    stock_qty: str = Form("0"),
    reorder_level: str = Form("10"),
    category_id: str = Form(""),
    supplier_id: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    try:
        product = catalog.get_product(product_id)
    except DomainError:
        return RedirectResponse("/products?err=Product+not+found", status_code=303)
    form = {
        "sku": sku,
        "name": name,
        "price": price,
        "cost": cost,
        "stock_qty": stock_qty,
        "reorder_level": reorder_level,
        "category_id": category_id,
        "supplier_id": supplier_id,
    }
    try:
        catalog.update_product(
            product_id,
            sku=sku,
            name=name,
            price_cents=parse_money_to_cents(price),
            cost_cents=parse_money_to_cents(cost),
            stock_qty=parse_int(stock_qty),
            reorder_level=parse_int(reorder_level, 10),
            category_id=parse_int(category_id) or None,
            supplier_id=parse_int(supplier_id) or None,
        )
    except (DomainError, ValueError) as exc:
        return _form_context(
            request, user, db, product=product, error=str(exc), form=form, status_code=400
        )
    return RedirectResponse("/products?ok=Product+updated", status_code=303)


@router.post("/products/{product_id}/toggle")
def product_toggle(
    product_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    try:
        product = catalog.get_product(product_id)
        catalog.set_product_active(product_id, not product.is_active)
    except DomainError:
        return RedirectResponse("/products?err=Product+not+found", status_code=303)
    return RedirectResponse("/products?ok=Product+status+changed", status_code=303)


@router.post("/categories")
def category_create(
    name: str = Form(""),
    description: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        CatalogService(db).create_category(name, description)
    except DomainError as exc:
        return RedirectResponse(f"/products?err={exc}", status_code=303)
    return RedirectResponse("/products?ok=Category+added", status_code=303)


@router.post("/suppliers")
def supplier_create(
    name: str = Form(""),
    contact_person: str = Form(""),
    phone: str = Form(""),
    email: str = Form(""),
    address: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        CatalogService(db).create_supplier(name, contact_person, phone, email, address)
    except DomainError as exc:
        return RedirectResponse(f"/products?err={exc}", status_code=303)
    return RedirectResponse("/products?ok=Supplier+added", status_code=303)
