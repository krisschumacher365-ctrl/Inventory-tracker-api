"""
Inventory Schemas
==================
Pydantic request/response schemas for categories and products.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator


# ── Category Schemas ──────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str
    description: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1 or len(v) > 100:
            raise ValueError("Category name must be 1-100 characters")
        return v


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class CategoryResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Product Schemas ───────────────────────────────────────────────────

class ProductCreate(BaseModel):
    name: str
    sku: str
    description: Optional[str] = None
    barcode: Optional[str] = None
    category_id: Optional[str] = None
    quantity: int = 0
    low_stock_threshold: int = 10
    cost_price: float = 0.0
    sell_price: float = 0.0

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1 or len(v) > 200:
            raise ValueError("Product name must be 1-200 characters")
        return v

    @field_validator("sku")
    @classmethod
    def validate_sku(cls, v: str) -> str:
        v = v.strip().upper()
        if len(v) < 1 or len(v) > 50:
            raise ValueError("SKU must be 1-50 characters")
        if not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError("SKU must be alphanumeric (dashes and underscores allowed)")
        return v

    @field_validator("quantity")
    @classmethod
    def validate_quantity(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Quantity cannot be negative")
        return v

    @field_validator("cost_price", "sell_price")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Price cannot be negative")
        return round(v, 2)


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    barcode: Optional[str] = None
    category_id: Optional[str] = None
    quantity: Optional[int] = None
    low_stock_threshold: Optional[int] = None
    cost_price: Optional[float] = None
    sell_price: Optional[float] = None
    is_active: Optional[bool] = None


class StockAdjustment(BaseModel):
    """Add or remove stock. Positive = add, negative = remove."""
    adjustment: int
    reason: Optional[str] = None


class ProductResponse(BaseModel):
    id: str
    name: str
    sku: str
    description: Optional[str]
    barcode: Optional[str]
    category_id: Optional[str]
    quantity: int
    low_stock_threshold: int
    cost_price: float
    sell_price: float
    is_active: bool
    is_low_stock: bool
    profit_margin: float
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class InventoryStats(BaseModel):
    total_products: int
    total_categories: int
    total_stock_value: float
    total_retail_value: float
    low_stock_count: int
    out_of_stock_count: int
