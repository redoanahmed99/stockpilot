"""Sales and invoice routes."""

from __future__ import annotations

import json
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import DISCOUNT_FLAT, DISCOUNT_NONE, User
from ..security import require_admin, require_user
from ..services.catalog_service import CatalogService
from ..services.customer_service import CustomerService
from ..services.errors import DomainError
from ..services.sales_service import SaleLineInput, SalesService
from ..templating import templates
from ..utils import parse_int, parse_money_to_cents

router = APIRouter()


def _fail(path: str, exc: object) -> RedirectResponse:
    return RedirectResponse(f"{path}?err={quote(str(exc))}", status_code=303)


@router.get("/sales")
def sales_list(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        "sales/list.html",
        {
            "request": request,
            "user": user,
            "invoices": SalesService(db).list_invoices(),
        },
    )


@router.get("/sales/new")
def sale_new(
    request: Request,
    err: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    return templates.TemplateResponse(
        "sales/new.html",
        {
            "request": request,
            "user": user,
            "customers": CustomerService(db).list_customers(),
            "products": catalog.list_products(),
            "error": err or None,
        },
    )


@router.post("/sales")
def sale_create(
    customer_id: str = Form(""),
    items_json: str = Form("[]"),
    discount_kind: str = Form(DISCOUNT_NONE),
    discount_value: str = Form("0"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        raw_items = json.loads(items_json or "[]")
        if not isinstance(raw_items, list):
            raise ValueError("Invalid cart payload")
        items = [
            SaleLineInput(
                product_id=parse_int(str(item.get("product_id", 0))),
                quantity=parse_int(str(item.get("quantity", 0))),
            )
            for item in raw_items
        ]
        if discount_kind == DISCOUNT_FLAT:
            discount_amount = float(parse_money_to_cents(discount_value))
        else:
            discount_amount = float(discount_value or 0)

        invoice = SalesService(db).create_invoice(
            customer_id=parse_int(customer_id) or None,
            items=items,
            discount_kind=discount_kind or DISCOUNT_NONE,
            discount_value=discount_amount,
            user_id=user.id,
        )
    except (DomainError, ValueError, json.JSONDecodeError) as exc:
        return _fail("/sales/new", exc)
    return RedirectResponse(f"/sales/{invoice.id}?ok=Invoice+created", status_code=303)


@router.get("/sales/{invoice_id}")
def sale_detail(
    invoice_id: int,
    request: Request,
    ok: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        invoice = SalesService(db).get_invoice(invoice_id)
    except DomainError:
        return RedirectResponse("/sales?err=Invoice+not+found", status_code=303)
    return templates.TemplateResponse(
        "sales/detail.html",
        {"request": request, "user": user, "invoice": invoice, "ok": ok or None},
    )


@router.post("/sales/{invoice_id}/pay")
def sale_pay(
    invoice_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        SalesService(db).mark_paid(invoice_id)
    except DomainError as exc:
        return _fail(f"/sales/{invoice_id}", exc)
    return RedirectResponse(f"/sales/{invoice_id}?ok=Invoice+marked+paid", status_code=303)


@router.post("/sales/{invoice_id}/void")
def sale_void(
    invoice_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        SalesService(db).void_invoice(invoice_id, user_id=user.id)
    except DomainError as exc:
        return _fail(f"/sales/{invoice_id}", exc)
    return RedirectResponse(f"/sales/{invoice_id}?ok=Invoice+voided", status_code=303)
