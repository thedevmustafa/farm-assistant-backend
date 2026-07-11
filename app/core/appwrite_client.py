"""
app/core/appwrite_client.py
────────────────────────────
Provides a single shared Appwrite client and TablesDB service instance.

Key design decisions:
  - Singleton pattern: the Client is created once at module import time.
    Because Gunicorn uses --preload, this happens in the master process
    and is shared (Copy-on-Write) across all worker processes, saving
    socket setup overhead per worker.
  - Thread-safe: the Appwrite SDK is stateless per request (no persistent
    socket); each call opens its own HTTP connection through the SDK's
    internal requests session.
"""

from appwrite.client import Client
from appwrite.services.tables_db import TablesDB
from app.core.config import get_settings

_settings = get_settings()

# ── Build client once ───────────────────────────────────────────────────────
_client = Client()
_client.set_endpoint(_settings.appwrite_endpoint)
_client.set_project(_settings.appwrite_project_id)
_client.set_key(_settings.appwrite_api_key)

# ── Expose the service interfaces ───────────────────────────────────────────
tables_db: TablesDB = TablesDB(_client)
database_id: str = _settings.appwrite_database_id
