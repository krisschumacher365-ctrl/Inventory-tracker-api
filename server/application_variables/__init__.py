"""
Application Variables
=====================
This is the ONLY folder you need to modify when creating a new project
from this base template. Everything here gets imported by the core framework.

Files in this folder:
─────────────────────
  app_identity.py    → App name, version, description, org name
  app_features.py    → Toggle features on/off (Redis, Postgres, background tasks)
  app_routes.py      → Register your custom route modules here
  app_models.py      → Register your custom database models here
  app_schemas.py     → Your app-specific Pydantic request/response schemas
  app_tasks.py       → Background task definitions (email, notifications, etc.)
  app_permissions.py → Custom roles and permission mappings

How to create a new project from this base:
───────────────────────────────────────────
  1. Copy the entire server/ folder
  2. Edit the files in application_variables/
  3. Create your models in app/models/
  4. Create your routes in app/routes/
  5. Run: python run.py
"""
