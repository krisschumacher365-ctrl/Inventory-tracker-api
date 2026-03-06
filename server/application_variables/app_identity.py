"""
App Identity
=============
Change these values for each new project.
These are used throughout the framework — in logs, certificates,
database names, API docs, and server startup messages.

┌─────────────────────────────────────────────────────────┐
│  CHANGE THESE FOR EVERY NEW PROJECT                     │
└─────────────────────────────────────────────────────────┘
"""

# ── Application Identity ─────────────────────────────────────────────
APP_NAME = "Inventory Tracker API"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "Secure inventory management API with stock tracking and low-stock alerts"

# ── Organization (used in TLS certificate generation) ─────────────────
ORG_NAME = "Kriss Dev"
ORG_COUNTRY = "US"
ORG_STATE = "Development"
ORG_CITY = "Localhost"

# ── Database ──────────────────────────────────────────────────────────
# The filename for the SQLite database (without extension)
# For PostgreSQL, this becomes the database name
DB_NAME = "inventory"

# ── Logging ───────────────────────────────────────────────────────────
# Logger namespace — all log entries will be prefixed with this
LOG_NAMESPACE = "inventory"
# Log filename (without extension)
LOG_FILENAME = "inventory"

# ── API ───────────────────────────────────────────────────────────────
# Base path prefix for all API routes
API_PREFIX = "/api/v1"

# ── Trusted Hosts ─────────────────────────────────────────────────────
# Hosts allowed to connect (prevents Host header injection)
# Add your domain here for production
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
