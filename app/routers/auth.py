"""Login / logout routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..events import USER_LOGGED_IN, EventBus
from ..security import end_session, start_session
from ..services.auth_service import AuthService
from ..templating import templates

router = APIRouter()


@router.get("/login")
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        "login.html",
        {"request": request, "error": None, "email": ""},
    )


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    user = AuthService(db).authenticate(email, password)
    if user is None:
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "error": "Invalid email or password.",
                "email": email,
            },
            status_code=401,
        )
    start_session(request, user)
    EventBus.instance().emit(USER_LOGGED_IN, user_id=user.id, role=user.role)
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request):
    end_session(request)
    return RedirectResponse("/login", status_code=303)
