"""Dashboard and notifications routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_user
from ..services.notification_service import NotificationService
from ..services.report_service import ReportService
from ..templating import templates

router = APIRouter()


@router.get("/")
def dashboard(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    reports = ReportService(db)
    revenue_series = reports.revenue_by_day(14)
    max_revenue = max([point["cents"] for point in revenue_series] + [1])
    notifications = NotificationService(db).latest(6)
    summary = reports.summary()
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "summary": summary,
            "revenue_series": revenue_series,
            "max_revenue": max_revenue,
            "top_products": reports.top_products(5),
            "low_stock": reports.low_stock_products(),
            "recent_invoices": reports.recent_invoices(8),
            "notifications": notifications,
        },
    )


@router.post("/notifications/read")
def mark_notifications_read(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    NotificationService(db).mark_all_read()
    return RedirectResponse("/", status_code=303)
