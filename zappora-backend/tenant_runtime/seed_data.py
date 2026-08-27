"""Default business data seeded per vertical when a tenant goes live."""

from __future__ import annotations

from typing import Any, Dict, List


def _service(entity_id: str, name: str, price: int, duration_min: int, category: str = "general") -> Dict[str, Any]:
    return {
        "entity_type": "SERVICE",
        "entity_id": entity_id,
        "data": {
            "name": name,
            "price": price,
            "durationMin": duration_min,
            "category": category,
            "currency": "INR",
            "active": True,
        },
    }


VERTICAL_SEEDS: Dict[str, List[Dict[str, Any]]] = {
    "beauty": [
        _service("svc-haircut", "Haircut & Styling", 599, 45, "hair"),
        _service("svc-color", "Hair Color", 1499, 90, "hair"),
        _service("svc-facial", "Luxury Facial", 899, 60, "skin"),
        _service("svc-manicure", "Manicure", 499, 40, "nails"),
        _service("svc-massage", "Head Massage", 399, 30, "wellness"),
    ],
    "fitness": [
        _service("svc-yoga", "Yoga Class", 499, 60, "class"),
        _service("svc-pt", "Personal Training", 999, 60, "training"),
        _service("svc-zumba", "Zumba Session", 399, 45, "class"),
    ],
    "retail": [
        _service("svc-consult", "Product Consultation", 0, 15, "consult"),
        _service("svc-delivery", "Home Delivery", 99, 0, "delivery"),
    ],
    "healthcare": [
        _service("svc-consult", "General Consultation", 799, 30, "consult"),
        _service("svc-followup", "Follow-up Visit", 499, 20, "consult"),
    ],
    "default": [
        _service("svc-consult", "Consultation", 499, 30, "general"),
        _service("svc-premium", "Premium Service", 999, 60, "general"),
    ],
}


def seeds_for_vertical(vertical: str, app_name: str) -> List[Dict[str, Any]]:
    base = list(VERTICAL_SEEDS.get(vertical, VERTICAL_SEEDS["default"]))
    if app_name and base:
        base[0] = {**base[0], "data": {**base[0]["data"], "featured": True, "appName": app_name}}
    return base
