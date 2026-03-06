"""
App Routes
===========
Register your application-specific route modules here.
The base framework handles auth, health, and core routes automatically.

┌─────────────────────────────────────────────────────────┐
│  ADD YOUR CUSTOM ROUTES HERE                            │
└─────────────────────────────────────────────────────────┘

Each entry is a dict with:
  - module: import path to the router module
  - attr:   name of the APIRouter instance (default: "router")
  - prefix: optional URL prefix override
  - tags:   optional list of OpenAPI tags

Example:
    CUSTOM_ROUTES = [
        {
            "module": "app.routes.products",
            "attr": "router",
        },
        {
            "module": "app.routes.orders",
            "attr": "router",
            "tags": ["Orders"],
        },
    ]
"""

# Add your route modules here
CUSTOM_ROUTES: list[dict] = [
    {
        "module": "app.routes.categories",
        "attr": "router",
    },
    {
        "module": "app.routes.products",
        "attr": "router",
    },
]
