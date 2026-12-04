"""Repository layer (Structural -> Repository pattern).

Repositories own SQLAlchemy queries. Services depend on these objects instead of
writing SQL, which keeps business rules testable with simple mocks/fakes.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Generic, TypeVar

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import Base
from ..models import (
    Category,
    Customer,
    Invoice,
    Notification,
    Product,
    Setting,
    StockMovement,
    Supplier,
    User,
)

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, obj_id: int) -> T | None:
        return self.db.get(self.model, obj_id)

    def list(self) -> list[T]:
        return list(self.db.scalars(select(self.model)).all())

    def add(self, obj: T) -> T:
        self.db.add(obj)
        self.db.flush()
        return obj

    def delete(self, obj: T) -> None:
        self.db.delete(obj)
        self.db.flush()

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(self.model)) or 0)


class UserRepository(BaseRepository[User]):
    model = User

    def find_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.strip().lower()))

    def list_users(self) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.name)).all())


class CategoryRepository(BaseRepository[Category]):
    model = Category

    def find_by_name(self, name: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.name == name))

    def ordered(self) -> list[Category]:
        return list(self.db.scalars(select(Category).order_by(Category.name)).all())


class SupplierRepository(BaseRepository[Supplier]):
    model = Supplier

    def ordered(self) -> list[Supplier]:
        return list(self.db.scalars(select(Supplier).order_by(Supplier.name)).all())


class ProductRepository(BaseRepository[Product]):
    model = Product

    def search(
        self,
        term: str = "",
        include_inactive: bool = False,
        category_id: int | None = None,
    ) -> list[Product]:
        stmt = select(Product)
        if not include_inactive:
            stmt = stmt.where(Product.is_active.is_(True))
        if category_id is not None:
            stmt = stmt.where(Product.category_id == category_id)
        term = term.strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
        return list(self.db.scalars(stmt.order_by(Product.name)).all())

    def find_by_sku(self, sku: str) -> Product | None:
        return self.db.scalar(select(Product).where(Product.sku == sku.strip()))

    def low_stock(self) -> list[Product]:
        stmt = (
            select(Product)
            .where(Product.is_active.is_(True))
            .where(Product.stock_qty <= Product.reorder_level)
            .order_by(Product.stock_qty)
        )
        return list(self.db.scalars(stmt).all())


class CustomerRepository(BaseRepository[Customer]):
    model = Customer

    def search(self, term: str = "") -> list[Customer]:
        stmt = select(Customer)
        term = term.strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    Customer.name.ilike(like),
                    Customer.email.ilike(like),
                    Customer.phone.ilike(like),
                )
            )
        return list(self.db.scalars(stmt.order_by(Customer.name)).all())


class InvoiceRepository(BaseRepository[Invoice]):
    model = Invoice

    def list_recent(self, limit: int = 20) -> list[Invoice]:
        stmt = select(Invoice).order_by(Invoice.created_at.desc()).limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_all(self) -> list[Invoice]:
        return list(self.db.scalars(select(Invoice).order_by(Invoice.created_at.desc())).all())

    def next_number(self) -> str:
        year = datetime.now(UTC).year
        prefix = f"INV-{year}-"
        numbers = self.db.scalars(
            select(Invoice.number).where(Invoice.number.like(f"{prefix}%"))
        ).all()
        highest = 0
        for number in numbers:
            try:
                highest = max(highest, int(number.rsplit("-", 1)[1]))
            except (IndexError, ValueError):
                continue
        return f"{prefix}{highest + 1:04d}"

    def paid_total_cents(self) -> int:
        stmt = select(func.coalesce(func.sum(Invoice.total_cents), 0)).where(
            Invoice.status == "paid"
        )
        return int(self.db.scalar(stmt) or 0)

    def count_by_status(self, status: str) -> int:
        stmt = select(func.count()).select_from(Invoice).where(Invoice.status == status)
        return int(self.db.scalar(stmt) or 0)


class StockMovementRepository(BaseRepository[StockMovement]):
    model = StockMovement

    def recent(self, limit: int = 30) -> list[StockMovement]:
        stmt = select(StockMovement).order_by(StockMovement.created_at.desc()).limit(limit)
        return list(self.db.scalars(stmt).all())


class NotificationRepository(BaseRepository[Notification]):
    model = Notification

    def latest(self, limit: int = 10) -> list[Notification]:
        stmt = select(Notification).order_by(Notification.created_at.desc()).limit(limit)
        return list(self.db.scalars(stmt).all())

    def unread_count(self) -> int:
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(Notification.is_read.is_(False))
        )
        return int(self.db.scalar(stmt) or 0)

    def mark_all_read(self) -> None:
        for note in self.db.scalars(
            select(Notification).where(Notification.is_read.is_(False))
        ).all():
            note.is_read = True
        self.db.flush()


class SettingRepository(BaseRepository[Setting]):
    model = Setting

    def get_value(self, key: str, default: str | None = None) -> str | None:
        setting = self.db.get(Setting, key)
        return setting.value if setting is not None else default

    def get_float(self, key: str, default: float) -> float:
        raw = self.get_value(key)
        try:
            return float(raw) if raw is not None else default
        except (TypeError, ValueError):
            return default

    def set_value(self, key: str, value: str) -> Setting:
        setting = self.db.get(Setting, key)
        if setting is None:
            setting = Setting(key=key, value=value)
            self.db.add(setting)
        else:
            setting.value = value
        self.db.flush()
        return setting
