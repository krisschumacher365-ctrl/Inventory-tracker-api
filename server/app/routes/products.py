"""
Product Routes
===============
CRUD endpoints for inventory products with stock management.
All routes require authentication.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.models.product import Product
from app.models.category import Category
from app.models.user import User, AuditLog
from app.security.auth import get_current_user
from app.schemas.inventory import (
    ProductCreate, ProductUpdate, ProductResponse,
    StockAdjustment, InventoryStats,
)

router = APIRouter(prefix="/api/v1/products", tags=["Products"])


# ── Create ────────────────────────────────────────────────────────────

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a new product to inventory."""
    # Check duplicate SKU
    existing = await db.execute(
        select(Product).where(Product.sku == data.sku)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A product with this SKU already exists")

    # Check barcode uniqueness if provided
    if data.barcode:
        existing = await db.execute(
            select(Product).where(Product.barcode == data.barcode)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="A product with this barcode already exists")

    # Validate category exists if provided
    if data.category_id:
        cat = await db.execute(
            select(Category).where(Category.id == data.category_id)
        )
        if not cat.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Category not found")

    product = Product(
        name=data.name.strip(),
        sku=data.sku,
        description=data.description,
        barcode=data.barcode,
        category_id=data.category_id,
        quantity=data.quantity,
        low_stock_threshold=data.low_stock_threshold,
        cost_price=data.cost_price,
        sell_price=data.sell_price,
    )
    db.add(product)
    await db.flush()
    await db.refresh(product)
    return product


# ── List / Search ─────────────────────────────────────────────────────

@router.get("/", response_model=list[ProductResponse])
async def list_products(
    skip: int = 0,
    limit: int = 50,
    search: str = "",
    category_id: str = "",
    low_stock_only: bool = False,
    active_only: bool = True,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List products with filtering:
    - search: filter by name or SKU
    - category_id: filter by category
    - low_stock_only: show only items at/below threshold
    - active_only: hide deactivated products
    """
    query = select(Product).order_by(Product.name).offset(skip).limit(limit)

    if active_only:
        query = query.where(Product.is_active == True)

    if search:
        search_term = f"%{search}%"
        query = query.where(
            Product.name.ilike(search_term) | Product.sku.ilike(search_term)
        )

    if category_id:
        query = query.where(Product.category_id == category_id)

    result = await db.execute(query)
    products = list(result.scalars().all())

    if low_stock_only:
        products = [p for p in products if p.is_low_stock]

    return products


# ── Get Single ────────────────────────────────────────────────────────

@router.get("/stats", response_model=InventoryStats)
async def get_inventory_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get inventory overview statistics."""
    products_result = await db.execute(
        select(Product).where(Product.is_active == True)
    )
    products = list(products_result.scalars().all())

    categories_result = await db.execute(
        select(func.count()).select_from(Category).where(Category.is_active == True)
    )
    total_categories = categories_result.scalar() or 0

    total_stock_value = sum(p.cost_price * p.quantity for p in products)
    total_retail_value = sum(p.sell_price * p.quantity for p in products)
    low_stock = sum(1 for p in products if p.is_low_stock and p.quantity > 0)
    out_of_stock = sum(1 for p in products if p.quantity == 0)

    return InventoryStats(
        total_products=len(products),
        total_categories=total_categories,
        total_stock_value=round(total_stock_value, 2),
        total_retail_value=round(total_retail_value, 2),
        low_stock_count=low_stock,
        out_of_stock_count=out_of_stock,
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single product by ID."""
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


# ── Update ────────────────────────────────────────────────────────────

@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    data: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update product details (not stock — use /stock for that)."""
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    update_fields = data.model_dump(exclude_unset=True)
    for field, value in update_fields.items():
        setattr(product, field, value)

    await db.flush()
    await db.refresh(product)
    return product


# ── Stock Adjustment ──────────────────────────────────────────────────

@router.post("/{product_id}/stock", response_model=ProductResponse)
async def adjust_stock(
    product_id: str,
    data: StockAdjustment,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Add or remove stock.
    - Positive adjustment: stock received
    - Negative adjustment: stock sold/damaged/lost

    Example: {"adjustment": 50, "reason": "New shipment from supplier"}
    Example: {"adjustment": -5, "reason": "Damaged in warehouse"}
    """
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    new_quantity = product.quantity + data.adjustment
    if new_quantity < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock. Current: {product.quantity}, Adjustment: {data.adjustment}",
        )

    old_quantity = product.quantity
    product.quantity = new_quantity
    await db.flush()

    # Audit log the stock change
    db.add(AuditLog(
        user_id=current_user.id,
        action="stock_adjustment",
        details=f"Product {product.sku}: {old_quantity} -> {new_quantity} ({data.adjustment:+d}). Reason: {data.reason or 'Not specified'}",
        severity="info",
    ))

    await db.refresh(product)
    return product


# ── Delete ────────────────────────────────────────────────────────────

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete a product (sets is_active=False)."""
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    product.is_active = False
    await db.flush()
