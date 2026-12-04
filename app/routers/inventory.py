"""Inventory routes: receive stock and manual adjustments."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_user
from ..services.catalog_service import CatalogService
from ..services.errors import DomainError
from ..services.inventory_service import InventoryService
from ..templating import templates
from ..utils import parse_int

router = APIRouter()


@router.get("/inventory")
def inventory_page(
    request: Request,
    q: str = "",
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    catalog = CatalogService(db)
    inventory = InventoryService(db)
    products = catalog.list_products(term=q, include_inactive=True)
    return templates.TemplateResponse(
        "inventory/list.html",
        {
            "request": request,
            "user": user,
            "products": products,
            "suppliers": catalog.list_suppliers(),
            "movements": inventory.recent_movements(25),
            "low_stock": catalog.low_stock_products(),
            "term": q,
        },
    )


@router.post("/inventory/receive")
def receive_stock(
    product_id: str = Form(""),
    quantity: str = Form("0"),
    supplier_id: str = Form(""),
    note: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        InventoryService(db).receive_stock(
            product_id=parse_int(product_id),
            quantity=parse_int(quantity),
            supplier_id=parse_int(supplier_id) or None,
            note=note,
            user_id=user.id,
        )
    except (DomainError, ValueError) as exc:
        return RedirectResponse(f"/inventory?err={exc}", status_code=303)
    return RedirectResponse("/inventory?ok=Stock+received", status_code=303)


@router.post("/inventory/adjust")
def adjust_stock(
    product_id: str = Form(""),
    new_quantity: str = Form("0"),
    reason: str = Form(""),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        InventoryService(db).adjust_stock(
            product_id=parse_int(product_id),
            new_quantity=parse_int(new_quantity),
            reason=reason,
            user_id=user.id,
        )
    except (DomainError, ValueError) as exc:
        return RedirectResponse(f"/inventory?err={exc}", status_code=303)
    return RedirectResponse("/inventory?ok=Stock+adjusted", status_code=303)
