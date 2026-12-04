"""Reports page."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_user
from ..services.report_service import ReportService
from ..templating import templates

router = APIRouter()


@router.get("/reports")
def reports_page(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    reports = ReportService(db)
    revenue_series = reports.revenue_by_day(30)
    max_revenue = max([point["cents"] for point in revenue_series] + [1])
    return templates.TemplateResponse(
        "reports.html",
        {
            "request": request,
            "user": user,
            "summary": reports.summary(),
            "revenue_series": revenue_series,
            "max_revenue": max_revenue,
            "top_products": reports.top_products(8),
            "by_category": reports.sales_by_category(),
            "low_stock": reports.low_stock_products(),
        },
    )
