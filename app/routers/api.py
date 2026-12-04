"""JSON API documented with OpenAPI / Swagger UI (the new tool for this project)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import __version__
from ..db import get_db
from ..models import User
from ..schemas import (
    CustomerOut,
    HealthOut,
    InvoiceCreateIn,
    InvoiceOut,
    ProductOut,
    ReportSummaryOut,
    TopProductOut,
)
from ..security import require_user
from ..services.catalog_service import CatalogService
from ..services.customer_service import CustomerService
from ..services.errors import DomainError
from ..services.report_service import ReportService
from ..services.sales_service import SaleLineInput, SalesService

router = APIRouter(prefix="/api", tags=["API"])


def _product_out(product) -> ProductOut:
    return ProductOut(
        id=product.id,
        sku=product.sku,
        name=product.name,
        price_cents=product.price_cents,
        cost_cents=product.cost_cents,
        stock_qty=product.stock_qty,
        reorder_level=product.reorder_level,
        is_active=product.is_active,
        category=product.category.name if product.category else None,
        supplier=product.supplier.name if product.supplier else None,
    )


@router.get("/health", response_model=HealthOut, summary="Service health check")
def health() -> HealthOut:
    """Public endpoint used by uptime checks and the CI smoke test."""
    return HealthOut(status="ok", version=__version__)


@router.get("/products", response_model=list[ProductOut], summary="List products")
def api_products(
    q: str = Query("", description="Search by product name or SKU"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> list[ProductOut]:
    products = CatalogService(db).list_products(term=q)
    return [_product_out(product) for product in products]


@router.get("/products/{product_id}", response_model=ProductOut, summary="Get one product")
def api_product(
    product_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> ProductOut:
    try:
        return _product_out(CatalogService(db).get_product(product_id))
    except DomainError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/customers", response_model=list[CustomerOut], summary="List customers")
def api_customers(
    q: str = Query("", description="Search by name, email or phone"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> list[CustomerOut]:
    return [
        CustomerOut.model_validate(customer)
        for customer in CustomerService(db).list_customers(q)
    ]


@router.get("/invoices", response_model=list[InvoiceOut], summary="List invoices")
def api_invoices(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> list[InvoiceOut]:
    return [
        InvoiceOut.model_validate(invoice)
        for invoice in SalesService(db).list_invoices(limit=100)
    ]


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut, summary="Get one invoice")
def api_invoice(
    invoice_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    try:
        return InvoiceOut.model_validate(SalesService(db).get_invoice(invoice_id))
    except DomainError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/invoices", response_model=InvoiceOut, status_code=201, summary="Create an invoice")
def api_create_invoice(
    payload: InvoiceCreateIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> InvoiceOut:
    """Price a basket, move stock and persist an invoice in one transaction."""
    try:
        invoice = SalesService(db).create_invoice(
            customer_id=payload.customer_id,
            items=[
                SaleLineInput(product_id=line.product_id, quantity=line.quantity)
                for line in payload.items
            ],
            discount_kind=payload.discount_kind,
            discount_value=payload.discount_value,
            user_id=user.id,
        )
    except DomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return InvoiceOut.model_validate(invoice)


@router.get("/reports/summary", response_model=ReportSummaryOut, summary="Dashboard totals")
def api_report_summary(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> ReportSummaryOut:
    return ReportSummaryOut(**ReportService(db).summary())


@router.get(
    "/reports/top-products",
    response_model=list[TopProductOut],
    summary="Best selling products",
)
def api_top_products(
    limit: int = Query(5, ge=1, le=50),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
) -> list[TopProductOut]:
    return [TopProductOut(**row) for row in ReportService(db).top_products(limit)]
