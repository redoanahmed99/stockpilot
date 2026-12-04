"""Customer business logic."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import Customer
from ..patterns.repositories import CustomerRepository
from .errors import NotFound, ValidationError


class CustomerService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.customers = CustomerRepository(db)

    def list_customers(self, term: str = "") -> list[Customer]:
        return self.customers.search(term)

    def get_customer(self, customer_id: int) -> Customer:
        customer = self.customers.get(customer_id)
        if customer is None:
            raise NotFound("Customer not found")
        return customer

    def create_customer(
        self,
        name: str,
        email: str = "",
        phone: str = "",
        address: str = "",
    ) -> Customer:
        name = name.strip()
        if not name:
            raise ValidationError("Customer name is required")
        customer = Customer(
            name=name,
            email=email.strip(),
            phone=phone.strip(),
            address=address.strip(),
        )
        self.customers.add(customer)
        self.db.commit()
        return customer

    def update_customer(self, customer_id: int, **fields: object) -> Customer:
        customer = self.get_customer(customer_id)
        name = str(fields.get("name", customer.name)).strip()
        if not name:
            raise ValidationError("Customer name is required")
        customer.name = name
        customer.email = str(fields.get("email", customer.email)).strip()
        customer.phone = str(fields.get("phone", customer.phone)).strip()
        customer.address = str(fields.get("address", customer.address)).strip()
        self.db.commit()
        return customer
