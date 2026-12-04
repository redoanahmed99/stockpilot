"""Domain-level exceptions shared by services and routes."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for expected business-rule failures."""


class ValidationError(DomainError):
    pass


class NotFound(DomainError):
    pass


class DuplicateSKU(ValidationError):
    pass


class InsufficientStock(DomainError):
    def __init__(self, product_name: str, available: int, requested: int) -> None:
        self.product_name = product_name
        self.available = available
        self.requested = requested
        super().__init__(
            f"Not enough stock for {product_name}: requested {requested}, available {available}"
        )
