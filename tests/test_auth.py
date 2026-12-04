"""Authentication and user-management tests."""

from __future__ import annotations

import pytest

from app import config
from app.security import hash_password, verify_password
from app.services.auth_service import AuthService
from app.services.errors import NotFound, ValidationError


class TestPasswordHashing:
    def test_hash_and_verify(self):
        hashed = hash_password("Secret@123")
        assert hashed != "Secret@123"
        assert verify_password("Secret@123", hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("Secret@123")
        assert verify_password("wrong", hashed) is False

    def test_malformed_hash(self):
        assert verify_password("x", "not-a-bcrypt-hash") is False


class TestAuthService:
    def test_default_admin_can_authenticate(self, db):
        user = AuthService(db).authenticate(
            config.DEFAULT_ADMIN_EMAIL, config.DEFAULT_ADMIN_PASSWORD
        )
        assert user is not None
        assert user.role == "admin"

    def test_wrong_password_rejected(self, db):
        assert AuthService(db).authenticate(config.DEFAULT_ADMIN_EMAIL, "nope") is None

    def test_unknown_email_rejected(self, db):
        assert AuthService(db).authenticate("ghost@example.com", "whatever") is None

    def test_inactive_user_rejected(self, db):
        service = AuthService(db)
        user = service.authenticate(config.DEFAULT_ADMIN_EMAIL, config.DEFAULT_ADMIN_PASSWORD)
        service.set_active(user.id, False)
        assert service.authenticate(config.DEFAULT_ADMIN_EMAIL, config.DEFAULT_ADMIN_PASSWORD) is None

    def test_create_user(self, db):
        user = AuthService(db).create_user("Bob", "BOB@Example.com", "Passw0rd", "staff")
        assert user.email == "bob@example.com"
        assert user.role == "staff"
        assert AuthService(db).authenticate("bob@example.com", "Passw0rd") is not None

    def test_duplicate_email_rejected(self, db):
        service = AuthService(db)
        service.create_user("Bob", "bob@example.com", "Passw0rd")
        with pytest.raises(ValidationError):
            service.create_user("Bob 2", "bob@example.com", "Passw0rd")

    def test_validation_rules(self, db):
        service = AuthService(db)
        with pytest.raises(ValidationError):
            service.create_user("", "a@b.com", "Passw0rd")
        with pytest.raises(ValidationError):
            service.create_user("Name", "not-an-email", "Passw0rd")
        with pytest.raises(ValidationError):
            service.create_user("Name", "a@b.com", "short")
        with pytest.raises(ValidationError):
            service.create_user("Name", "a@b.com", "Passw0rd", role="manager")

    def test_set_role(self, db):
        service = AuthService(db)
        user = service.create_user("Bob", "bob@example.com", "Passw0rd")
        assert service.set_role(user.id, "admin").role == "admin"
        with pytest.raises(ValidationError):
            service.set_role(user.id, "owner")
        with pytest.raises(NotFound):
            service.set_role(9999, "staff")

    def test_set_active_missing_user(self, db):
        with pytest.raises(NotFound):
            AuthService(db).set_active(9999, False)
