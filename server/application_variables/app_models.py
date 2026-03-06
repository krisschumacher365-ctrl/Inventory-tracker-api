"""
App Models
===========
Register your application-specific database models here.
The base framework handles User, RefreshToken, and AuditLog automatically.

┌─────────────────────────────────────────────────────────┐
│  REGISTER YOUR CUSTOM MODELS HERE                       │
└─────────────────────────────────────────────────────────┘

Import your models so SQLAlchemy discovers them for table creation
and Alembic picks them up for migrations.

Example:
    from app.models.product import Product
    from app.models.order import Order, OrderItem
"""

# Import your custom models below this line:
from app.models.category import Category
from app.models.product import Product

# List all custom model classes for easy reference
CUSTOM_MODELS: list = [
    Category,
    Product,
]
