"""
CRUD Base Class
================
Generic Create/Read/Update/Delete operations for any SQLAlchemy model.
Inherit from this to avoid writing repetitive database queries.

Usage:
    from app.models.product import Product
    from app.database.crud import CRUDBase

    class ProductCRUD(CRUDBase[Product]):
        pass

    product_crud = ProductCRUD(Product)

    # In a route:
    product = await product_crud.get(db, product_id)
    products = await product_crud.get_multi(db, skip=0, limit=20)
    new = await product_crud.create(db, {"name": "Widget", "price": 9.99})
    updated = await product_crud.update(db, product_id, {"price": 12.99})
    await product_crud.delete(db, product_id)
"""

from typing import Any, Generic, Optional, Type, TypeVar

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class CRUDBase(Generic[ModelType]):
    """
    Generic CRUD operations for any model.
    Subclass this for model-specific queries.
    """

    def __init__(self, model: Type[ModelType]):
        self.model = model

    async def get(self, db: AsyncSession, id: str) -> Optional[ModelType]:
        """Get a single record by ID."""
        result = await db.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalar_one_or_none()

    async def get_multi(
        self,
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 100,
        order_by: str = "created_at",
        descending: bool = True,
    ) -> list[ModelType]:
        """Get multiple records with pagination."""
        order_col = getattr(self.model, order_by, None)
        if order_col is None:
            order_col = self.model.id

        if descending:
            order_col = order_col.desc()

        result = await db.execute(
            select(self.model)
            .order_by(order_col)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_field(
        self, db: AsyncSession, field: str, value: Any
    ) -> Optional[ModelType]:
        """Get a single record by an arbitrary field."""
        col = getattr(self.model, field)
        result = await db.execute(
            select(self.model).where(col == value)
        )
        return result.scalar_one_or_none()

    async def create(self, db: AsyncSession, data: dict[str, Any]) -> ModelType:
        """Create a new record from a dict of field values."""
        obj = self.model(**data)
        db.add(obj)
        await db.flush()  # Get the ID without committing
        await db.refresh(obj)
        return obj

    async def update(
        self, db: AsyncSession, id: str, data: dict[str, Any]
    ) -> Optional[ModelType]:
        """Update a record by ID. Returns the updated record or None."""
        # Remove None values and the ID field
        update_data = {k: v for k, v in data.items() if v is not None and k != "id"}
        if not update_data:
            return await self.get(db, id)

        await db.execute(
            update(self.model)
            .where(self.model.id == id)
            .values(**update_data)
        )
        await db.flush()
        return await self.get(db, id)

    async def delete(self, db: AsyncSession, id: str) -> bool:
        """Delete a record by ID. Returns True if deleted."""
        result = await db.execute(
            delete(self.model).where(self.model.id == id)
        )
        return result.rowcount > 0

    async def count(self, db: AsyncSession) -> int:
        """Count all records."""
        result = await db.execute(
            select(func.count()).select_from(self.model)
        )
        return result.scalar() or 0

    async def exists(self, db: AsyncSession, id: str) -> bool:
        """Check if a record exists by ID."""
        result = await db.execute(
            select(func.count()).select_from(self.model).where(self.model.id == id)
        )
        return (result.scalar() or 0) > 0
