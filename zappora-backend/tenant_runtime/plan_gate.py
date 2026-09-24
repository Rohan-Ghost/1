"""Plan-tier feature gates for tenant API routes."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

MODULE_ROUTES: Dict[str, Set[str]] = {
    "core": {"config", "health", "feed", "services", "profile", "stylists", "slots", "cart", "orders", "kitchen", "enrollments", "jobs", "consent", "patients", "encounters", "baa", "account"},
    "auth": {"auth"},
    "analytics": {"analytics"},
    "email": {"email"},
    "booking": {"bookings"},
    "crm": {"crm", "customers"},
    "payments": {"payments", "webhooks"},
    "whatsapp": {"whatsapp"},
    "maps": {"maps"},
    "inventory": {"inventory"},
    "push": {"push"},
    "white_label": {"branding"},
    "api_access": {"api-keys"},
    "ai_assistant": {"ai"},
    "role_management": {"roles"},
}


def tenant_allowed_modules(tenant: Dict[str, Any]) -> Set[str]:
    modules = tenant.get("modules") or {}
    allowed = {k.lower() for k, v in modules.items() if v}
    allowed.add("core")
    features = {f.lower() for f in tenant.get("features") or []}
    for feature in features:
        for module, routes in MODULE_ROUTES.items():
            if feature in routes or feature == module:
                allowed.add(module)
    api_modules = tenant.get("api_modules") or tenant.get("apiModules") or []
    allowed.update(m.lower() for m in api_modules)
    return allowed


def route_module(resource: str) -> str:
    resource = (resource or "").lower()
    for module, routes in MODULE_ROUTES.items():
        if resource in routes:
            return module
    return "core"


def check_route_access(tenant: Dict[str, Any], resource: str) -> Tuple[bool, Optional[str]]:
    if not resource:
        return True, None
    module = route_module(resource)
    if module == "core":
        return True, None
    allowed = tenant_allowed_modules(tenant)
    if module in allowed:
        return True, None
    plan = tenant.get("plan_id") or tenant.get("planId") or "launch"
    return False, f"Feature '{module}' is not included in plan '{plan}'. Upgrade required."
