"""Authentication and user-management business logic."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import User
from ..patterns.repositories import UserRepository
from ..security import hash_password, verify_password
from .errors import NotFound, ValidationError

VALID_ROLES = ("admin", "staff")


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def authenticate(self, email: str, password: str) -> User | None:
        user = self.users.find_by_email(email)
        if user is None or not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    def create_user(
        self,
        name: str,
        email: str,
        password: str,
        role: str = "staff",
        commit: bool = True,
    ) -> User:
        name = name.strip()
        email = email.strip().lower()
        if not name:
            raise ValidationError("Name is required")
        if "@" not in email:
            raise ValidationError("A valid email is required")
        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters")
        if role not in VALID_ROLES:
            raise ValidationError(f"Role must be one of {VALID_ROLES}")
        if self.users.find_by_email(email) is not None:
            raise ValidationError("An account with that email already exists")

        user = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
        )
        self.users.add(user)
        if commit:
            self.db.commit()
        return user

    def list_users(self) -> list[User]:
        return self.users.list_users()

    def set_active(self, user_id: int, active: bool) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("User not found")
        user.is_active = active
        self.db.commit()
        return user

    def set_role(self, user_id: int, role: str) -> User:
        if role not in VALID_ROLES:
            raise ValidationError(f"Role must be one of {VALID_ROLES}")
        user = self.users.get(user_id)
        if user is None:
            raise NotFound("User not found")
        user.role = role
        self.db.commit()
        return user
