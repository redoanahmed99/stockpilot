"""Administrator user-management routes."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_admin
from ..services.auth_service import AuthService
from ..services.errors import DomainError
from ..templating import templates

router = APIRouter()


@router.get("/users")
def user_list(
    request: Request,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        "users.html",
        {"request": request, "user": user, "users": AuthService(db).list_users()},
    )


@router.post("/users")
def user_create(
    name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    role: str = Form("staff"),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        AuthService(db).create_user(name, email, password, role)
    except DomainError as exc:
        return RedirectResponse(f"/users?err={quote(str(exc))}", status_code=303)
    return RedirectResponse("/users?ok=User+created", status_code=303)


@router.post("/users/{user_id}/toggle")
def user_toggle(
    user_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    service = AuthService(db)
    target = service.users.get(user_id)
    if target is None:
        return RedirectResponse("/users?err=User+not+found", status_code=303)
    service.set_active(user_id, not target.is_active)
    return RedirectResponse("/users?ok=User+status+changed", status_code=303)


@router.post("/users/{user_id}/role")
def user_change_role(
    user_id: int,
    role: str = Form("staff"),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        AuthService(db).set_role(user_id, role)
    except DomainError as exc:
        return RedirectResponse(f"/users?err={quote(str(exc))}", status_code=303)
    return RedirectResponse("/users?ok=Role+updated", status_code=303)
