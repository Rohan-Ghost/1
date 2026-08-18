"""
Unified API Lambda router for Zappora (backward-compatible entry).

Split handlers:
  handlers.billing_handler.handler  → billing routes
  handlers.deploy_handler.handler   → deploy routes
  handlers.preview_handler.handler  → preview routes
"""

from handlers.unified_handler import handler

__all__ = ["handler"]
