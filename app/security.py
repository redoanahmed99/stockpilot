"""Password hashing, session helpers and FastAPI auth dependencies."""

from __future__ import annotations

import bcrypt
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .db import get_db
from .models import User

SESSION_USER_ID = "user_id"
SESSION_ROLE = "role"
SESSION_NAME = "name"


class NotAuthenticated(Exception):
    """Raised when an HTML route needs a logged-in user."""


class Forbidden(Exception):
    """Raised when a logged-in user lacks the required role."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def start_session(request: Request, user: User) -> None:
    request.session[SESSION_USER_ID] = user.id
    request.session[SESSION_ROLE] = user.role
    request.session[SESSION_NAME] = user.name


def end_session(request: Request) -> None:
    request.session.clear()


def current_user_optional(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    user_id = request.session.get(SESSION_USER_ID)
    if not user_id:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        request.session.clear()
        return None
    return user


def require_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise NotAuthenticated()
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if not user.is_admin:
        raise Forbidden()
    return user
