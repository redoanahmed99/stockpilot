"""Design-pattern implementations used across StockPilot."""

from .factory import DocumentFactory, LineItemDraft
from .repositories import (
    BaseRepository,
    CategoryRepository,
    CustomerRepository,
    InvoiceRepository,
    NotificationRepository,
    ProductRepository,
    SettingRepository,
    StockMovementRepository,
    SupplierRepository,
    UserRepository,
)
from .strategies import (
    DiscountStrategy,
    FlatDiscount,
    NoDiscount,
    PercentageDiscount,
    SeasonalDiscount,
    get_discount_strategy,
    percent_of_cents,
)

__all__ = [
    "BaseRepository",
    "CategoryRepository",
    "CustomerRepository",
    "DocumentFactory",
    "DiscountStrategy",
    "FlatDiscount",
    "InvoiceRepository",
    "LineItemDraft",
    "NoDiscount",
    "NotificationRepository",
    "PercentageDiscount",
    "ProductRepository",
    "SeasonalDiscount",
    "SettingRepository",
    "StockMovementRepository",
    "SupplierRepository",
    "UserRepository",
    "get_discount_strategy",
    "percent_of_cents",
]
