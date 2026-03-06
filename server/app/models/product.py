"""
Product Model
==============
Inventory items with stock tracking, pricing, and low-stock alerts.
"""

from sqlalchemy import Column, String, Integer, Float, Boolean, ForeignKey, Text
from app.models.base import Base, TimestampMixin, UUIDMixin


class Product(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "products"

    # ── Identity ─────────────────────────────────────────────────────
    name = Column(String(200), nullable=False, index=True)
    sku = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    barcode = Column(String(100), unique=True, nullable=True)

    # ── Category ─────────────────────────────────────────────────────
    category_id = Column(String(36), ForeignKey("categories.id"), nullable=True)

    # ── Stock ────────────────────────────────────────────────────────
    quantity = Column(Integer, default=0, nullable=False)
    low_stock_threshold = Column(Integer, default=10, nullable=False)

    # ── Pricing ──────────────────────────────────────────────────────
    cost_price = Column(Float, default=0.0, nullable=False)      # What you pay
    sell_price = Column(Float, default=0.0, nullable=False)      # What customer pays

    # ── Status ───────────────────────────────────────────────────────
    is_active = Column(Boolean, default=True, nullable=False)

    @property
    def is_low_stock(self) -> bool:
        """True if quantity is at or below the low stock threshold."""
        return self.quantity <= self.low_stock_threshold

    @property
    def profit_margin(self) -> float:
        """Calculate profit margin as a percentage."""
        if self.sell_price <= 0:
            return 0.0
        return round(((self.sell_price - self.cost_price) / self.sell_price) * 100, 2)

    def __repr__(self) -> str:
        return f"<Product {self.name} (SKU: {self.sku}, Qty: {self.quantity})>"
