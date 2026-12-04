"""Customer routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_user
from ..services.customer_service import CustomerService
from ..services.errors import DomainError
from ..templating import templates

router = APIRouter()


@router.get("/customers")
def customer_list(
    request: Request,
    q: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        "customers/list.html",
        {
            "request": request,
            "user": user,
            "customers": CustomerService(db).list_customers(q),
            "term": q,
        },
    )


@router.get("/customers/new")
def customer_new(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        "customers/form.html",
        {"request": request, "user": user, "customer": None, "form": {}, "error": None},
    )


@router.post("/customers")
def customer_create(
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    phone: str = Form(""),
    address: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    form = {"name": name, "email": email, "phone": phone, "address": address}
    try:
        CustomerService(db).create_customer(name, email, phone, address)
    except DomainError as exc:
        return templates.TemplateResponse(
            "customers/form.html",
            {"request": request, "user": user, "customer": None, "form": form, "error": str(exc)},
            status_code=400,
        )
    return RedirectResponse("/customers?ok=Customer+created", status_code=303)


@router.get("/customers/{customer_id}/edit")
def customer_edit(
    customer_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        customer = CustomerService(db).get_customer(customer_id)
    except DomainError:
        return RedirectResponse("/customers?err=Customer+not+found", status_code=303)
    form = {
        "name": customer.name,
        "email": customer.email,
        "phone": customer.phone,
        "address": customer.address,
    }
    return templates.TemplateResponse(
        "customers/form.html",
        {"request": request, "user": user, "customer": customer, "form": form, "error": None},
    )


@router.post("/customers/{customer_id}")
def customer_update(
    customer_id: int,
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    phone: str = Form(""),
    address: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    service = CustomerService(db)
    form = {"name": name, "email": email, "phone": phone, "address": address}
    try:
        service.update_customer(
            customer_id, name=name, email=email, phone=phone, address=address
        )
    except DomainError as exc:
        return templates.TemplateResponse(
            "customers/form.html",
            {
                "request": request,
                "user": user,
                "customer": service.customers.get(customer_id),
                "form": form,
                "error": str(exc),
            },
            status_code=400,
        )
    return RedirectResponse("/customers?ok=Customer+updated", status_code=303)
