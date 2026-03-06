# Inventory Tracker API

A **production-ready REST API** for inventory management, built with FastAPI and hardened with 10 layers of security. Manages products, categories, stock levels, and provides real-time inventory analytics — all behind JWT authentication.

> Built on the **Jenova Server** template — a reusable, security-first FastAPI backend designed for mobile and web applications.

---

## Features

### Inventory Management
- **Product CRUD** — Create, read, update, soft-delete products with SKU and barcode tracking
- **Category CRUD** — Organize products into categories
- **Stock Adjustments** — Add/remove inventory with audit trail (shipments, sales, damage, etc.)
- **Smart Alerts** — Low-stock and out-of-stock detection with configurable thresholds
- **Search & Filter** — Find products by name, SKU, category, or stock status
- **Inventory Stats** — Dashboard endpoint with total stock value, retail value, low/out-of-stock counts

### Security (10 Layers)
- **JWT Authentication** — Short-lived access tokens + single-use rotating refresh tokens
- **Argon2id Password Hashing** — Memory-hard hashing (winner of the Password Hashing Competition)
- **Fernet AES-128 Encryption** — At-rest encryption for sensitive data
- **HTTPS/TLS** — RSA-4096 encrypted transport
- **Brute-Force Protection** — Account lockout after failed attempts
- **Token Theft Detection** — Automatic revocation of all tokens if reuse is detected
- **Security Headers** — CSP, HSTS, X-Frame-Options, X-Content-Type-Options
- **Rate Limiting** — Sliding-window rate limiter (memory + Redis-ready)
- **Request ID Tracking** — Every request gets a unique trace ID
- **Audit Logging** — PII-redacting structured logs with full action trail

### Developer Experience
- **Interactive API Docs** — Auto-generated Swagger UI at `/docs`
- **Async Everything** — Fully async with SQLAlchemy 2.0 + aiosqlite
- **Configurable Template** — Swap project name, DB, routes via `application_variables/`
- **30 Integration Tests** — Comprehensive test suite covering all endpoints

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Framework | FastAPI 0.115 + Uvicorn |
| Database | SQLAlchemy 2.0 (async) — SQLite dev / PostgreSQL prod |
| Auth | python-jose (JWT), passlib (Argon2id + bcrypt) |
| Encryption | cryptography (Fernet AES, RSA-4096 TLS) |
| Validation | Pydantic 2.10 + email-validator |
| Testing | httpx (integration tests) |
| Python | 3.13 |

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Create new account |
| POST | `/api/v1/auth/token` | Login (get JWT tokens) |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| POST | `/api/v1/auth/logout` | Revoke tokens |
| GET | `/api/v1/auth/me` | Get current user info |

### Categories
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/categories/` | Create category |
| GET | `/api/v1/categories/` | List categories (paginated) |
| GET | `/api/v1/categories/{id}` | Get single category |
| PUT | `/api/v1/categories/{id}` | Update category |
| DELETE | `/api/v1/categories/{id}` | Soft-delete category |

### Products & Inventory
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/products/` | Add product |
| GET | `/api/v1/products/` | List/search/filter products |
| GET | `/api/v1/products/{id}` | Get single product |
| PUT | `/api/v1/products/{id}` | Update product |
| DELETE | `/api/v1/products/{id}` | Soft-delete product |
| POST | `/api/v1/products/{id}/stock` | Adjust stock (+/-) |
| GET | `/api/v1/products/stats` | Inventory analytics |

### Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Liveness check |
| GET | `/health/ready` | DB readiness check |

---

## Quick Start

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/inventory-tracker-api.git
cd inventory-tracker-api

# Create virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r server/requirements.txt

# Generate TLS certificates
cd server
python generate_certs.py

# Create .env from template
copy .env.example .env
# Edit .env and set your SECRET_KEY, JWT_SECRET_KEY, ENCRYPTION_KEY

# Run the server
python run.py
```

The API will be live at **https://localhost:8443**
Interactive docs at **https://localhost:8443/docs**

---

## Project Structure

```
server/
├── app/
│   ├── config.py                 # Settings from .env + app_variables
│   ├── main.py                   # FastAPI app with 6 middleware layers
│   ├── database/
│   │   ├── connection.py         # Async SQLAlchemy engine
│   │   └── crud.py               # Generic CRUD base class
│   ├── models/
│   │   ├── base.py               # UUID + Timestamp mixins
│   │   ├── user.py               # User, RefreshToken, AuditLog
│   │   ├── category.py           # Product categories
│   │   └── product.py            # Inventory products
│   ├── routes/
│   │   ├── auth_routes.py        # Register, login, refresh, logout
│   │   ├── health.py             # Health checks
│   │   ├── categories.py         # Category CRUD
│   │   └── products.py           # Product CRUD + stock + stats
│   ├── schemas/
│   │   ├── __init__.py           # Auth schemas
│   │   └── inventory.py          # Inventory request/response schemas
│   ├── security/
│   │   ├── auth.py               # JWT + OAuth2 + brute-force protection
│   │   ├── encryption.py         # Fernet AES + token hashing
│   │   ├── middleware.py         # Security headers + request tracking
│   │   ├── permissions.py        # RBAC roles & permissions
│   │   └── rate_limiter.py       # Sliding window rate limiter
│   └── utils/
│       ├── logging.py            # PII-redacting structured logger
│       ├── tasks.py              # Background task queue
│       └── validators.py         # Input sanitization
├── application_variables/        # Per-project configuration (swap to customize)
├── certs/                        # TLS certificates (gitignored)
├── data/                         # DB, logs, uploads (gitignored)
├── requirements.txt
├── run.py                        # Server entry point
└── test_inventory.py             # 30 integration tests
```

---

## Running Tests

```bash
# Start the server first, then in another terminal:
cd server
python test_inventory.py
```

```
=== AUTH ===
  PASS  Register user
  PASS  Login

=== CATEGORIES ===
  PASS  Create category
  PASS  Create category 2
  PASS  Reject duplicate category
  PASS  List categories
  PASS  Get category by ID
  PASS  Update category
  PASS  Reject duplicate rename
  PASS  404 for bad category ID

=== PRODUCTS ===
  PASS  Create product
  PASS  Create low-stock product
  PASS  Create out-of-stock product
  PASS  Reject duplicate SKU
  PASS  Reject bad category_id
  PASS  List products
  PASS  Search products by name
  PASS  Filter by category
  PASS  Low stock filter
  PASS  Get product by ID

=== STOCK MANAGEMENT ===
  PASS  Add stock (+50)
  PASS  Remove stock (-20)
  PASS  Reject over-removal

=== UPDATE / DELETE ===
  PASS  Update product
  PASS  Soft-delete category
  PASS  Deleted category hidden

=== INVENTORY STATS ===
  PASS  Get inventory stats
         → 3 products, 1 categories
         → Stock value: $1,956.00, Retail: $4,578.67
         → Low stock: 1, Out of stock: 1

=== AUTH ENFORCEMENT ===
  PASS  Categories require auth
  PASS  Products require auth
  PASS  Stats require auth

==================================================
  Results: 30/30 passed, 0 failed
==================================================
```

---

## Example: Stock Adjustment

```bash
# Add 50 units (new shipment arrived)
POST /api/v1/products/{id}/stock
{
    "adjustment": 50,
    "reason": "New shipment from supplier"
}

# Remove 5 units (damaged in warehouse)
POST /api/v1/products/{id}/stock
{
    "adjustment": -5,
    "reason": "Damaged in warehouse"
}
```

Every stock change is **audit-logged** with the user, old/new quantity, and reason.

---

## License

MIT

---

*Built by Kriss — 39 files, ~2,900 lines of Python*
