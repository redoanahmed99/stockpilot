"""Pydantic schemas for the JSON API (and the generated OpenAPI document)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HealthOut(BaseModel):
    status: str = Field(examples=["ok"])
    version: str = Field(examples=["1.0.0"])


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    price_cents: int = Field(description="Unit price in BDT cents")
    cost_cents: int
    stock_qty: int
    reorder_level: int
    is_active: bool
    category: str | None = None
    supplier: str | None = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str
    address: str


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int | None
    description: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    status: str
    subtotal_cents: int
    discount_cents: int
    tax_cents: int
    total_cents: int
    discount_kind: str
    discount_value: float
    created_at: datetime
    paid_at: datetime | None
    items: list[InvoiceItemOut] = []


class SaleLineIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class InvoiceCreateIn(BaseModel):
    customer_id: int | None = None
    items: list[SaleLineIn] = Field(min_length=1)
    discount_kind: str = Field(default="none", examples=["percentage", "flat", "seasonal", "none"])
    discount_value: float = Field(default=0.0, ge=0)


class ReportSummaryOut(BaseModel):
    revenue_cents: int
    invoice_count: int
    unpaid_count: int
    customer_count: int
    product_count: int
    low_stock_count: int


class TopProductOut(BaseModel):
    name: str
    quantity: int
    revenue_cents: int


class MessageOut(BaseModel):
    detail: str
