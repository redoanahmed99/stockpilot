"""First-run bootstrap helpers (default admin + settings)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from . import config
from .patterns.repositories import SettingRepository, UserRepository
from .services.auth_service import AuthService


def ensure_default_admin(db: Session) -> bool:
    """Create the bootstrap administrator only when no users exist yet."""
    if UserRepository(db).count() > 0:
        return False
    AuthService(db).create_user(
        name=config.DEFAULT_ADMIN_NAME,
        email=config.DEFAULT_ADMIN_EMAIL,
        password=config.DEFAULT_ADMIN_PASSWORD,
        role="admin",
    )
    return True


def ensure_default_settings(db: Session) -> None:
    settings = SettingRepository(db)
    if settings.get_value("tax_rate") is None:
        settings.set_value("tax_rate", str(config.DEFAULT_TAX_RATE))
    if settings.get_value("shop_name") is None:
        settings.set_value("shop_name", config.DEFAULT_SHOP_NAME)
    db.commit()
