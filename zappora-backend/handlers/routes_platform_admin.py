"""Zappora platform admin routes — allowlisted operators only."""

from __future__ import annotations

from typing import Any, Dict

from router import register, response
from services.platform_admin import assert_platform_admin, get_platform_bi_summary, get_platform_ops_catalog


def _handle_admin_me(event: Dict[str, Any], context) -> Dict[str, Any]:
    try:
        admin = assert_platform_admin(event)
        return response(200, {"admin": admin, "authorized": True}, event)
    except PermissionError as exc:
        return response(403, {"authorized": False, "error": str(exc)}, event)


def _handle_admin_bi(event: Dict[str, Any], context) -> Dict[str, Any]:
    try:
        admin = assert_platform_admin(event)
        summary = get_platform_bi_summary()
        return response(200, {"admin": admin, "summary": summary}, event)
    except PermissionError as exc:
        return response(403, {"authorized": False, "error": str(exc)}, event)
    except Exception as exc:
        return response(500, {"authorized": False, "error": f"Platform BI unavailable: {exc}"}, event)


def _handle_admin_catalog(event: Dict[str, Any], context) -> Dict[str, Any]:
    try:
        admin = assert_platform_admin(event)
        catalog = get_platform_ops_catalog()
        return response(200, {"admin": admin, **catalog}, event)
    except PermissionError as exc:
        return response(403, {"authorized": False, "error": str(exc)}, event)
    except Exception as exc:
        return response(500, {"authorized": False, "error": f"Platform catalog unavailable: {exc}"}, event)


def register_platform_admin_routes() -> None:
    register("GET", "/api/v1/platform/admin/me", _handle_admin_me)
    register("GET", "/api/v1/platform/admin/bi/summary", _handle_admin_bi)
    register("GET", "/api/v1/platform/admin/catalog", _handle_admin_catalog)


PLATFORM_ADMIN_PREFIXES = ["/api/v1/platform/admin"]
