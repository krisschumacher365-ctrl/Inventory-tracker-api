"""
App Schemas
============
Application-specific Pydantic request/response schemas.
The base framework provides auth schemas (UserCreate, TokenResponse, etc.)

┌─────────────────────────────────────────────────────────┐
│  PUT YOUR APP-SPECIFIC SCHEMAS HERE                     │
└─────────────────────────────────────────────────────────┘

Example:
    class ProductCreate(BaseModel):
        name: str
        price: float
        description: str = ""

    class ProductResponse(BaseModel):
        id: str
        name: str
        price: float
        created_at: datetime
"""

from pydantic import BaseModel

# Add your custom schemas below:
