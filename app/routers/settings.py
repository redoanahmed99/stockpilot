"""Shop settings (VAT rate, shop name). Administrator only."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import User
from ..patterns.repositories import SettingRepository
from ..security import require_admin
from ..templating import templates

router = APIRouter()


@router.get("/settings")
def settings_page(
    request: Request,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings = SettingRepository(db)
    return templates.TemplateResponse(
        "settings.html",
        {
            "request": request,
            "user": user,
            "tax_rate": settings.get_float("tax_rate", config.DEFAULT_TAX_RATE),
            "shop_name": settings.get_value("shop_name", config.DEFAULT_SHOP_NAME),
        },
    )


@router.post("/settings")
def settings_save(
    tax_rate: str = Form("5"),
    shop_name: str = Form(""),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        rate = float(tax_rate)
        if rate < 0 or rate > 100:
            raise ValueError("Tax rate must be between 0 and 100")
    except ValueError as exc:
        return RedirectResponse(f"/settings?err={quote(str(exc))}", status_code=303)

    settings = SettingRepository(db)
    settings.set_value("tax_rate", f"{rate:g}")
    settings.set_value("shop_name", shop_name.strip() or config.DEFAULT_SHOP_NAME)
    db.commit()
    return RedirectResponse("/settings?ok=Settings+saved", status_code=303)
