"""Default business data seeded per vertical when a tenant goes live."""

from __future__ import annotations

import hashlib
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


def _user(entity_id: str, email: str, name: str, role: str, password: str) -> Dict[str, Any]:
    return {
        "entity_type": "USER",
        "entity_id": entity_id,
        "data": {
            "email": email.lower(),
            "name": name,
            "role": role,
            "passwordHash": hashlib.sha256(password.encode()).hexdigest(),
            "active": True,
        },
    }


def _slugify(name: str) -> str:
    return "".join(c for c in (name or "gym").lower() if c.isalnum())[:16] or "gym"


def _staff(entity_id: str, name: str, specialty: str, role: str = "stylist") -> Dict[str, Any]:
    return {
        "entity_type": "STAFF",
        "entity_id": entity_id,
        "data": {
            "name": name,
            "specialty": specialty,
            "role": role,
            "active": True,
        },
    }


def _default_users(app_name: str, vertical: str = "fitness") -> List[Dict[str, Any]]:
    slug = _slugify(app_name)
    if (vertical or "").lower() in ("beauty", "salon", "spa"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Salon Owner", "admin", "Admin@123"),
            _user("user-trainer", f"stylist@{slug}.in", "Lead Stylist", "trainer", "Trainer@123"),
            _user("user-member", f"client@{slug}.in", "Demo Client", "customer", "Member@123"),
        ]
    return [
        _user("user-admin", f"admin@{slug}.in", "Gym Owner", "admin", "Admin@123"),
        _user("user-trainer", f"trainer@{slug}.in", "Lead Trainer", "trainer", "Trainer@123"),
        _user("user-member", f"member@{slug}.in", "Demo Member", "customer", "Member@123"),
    ]


BEAUTY_STAFF = [
    _staff("staff-priya", "Priya Sharma", "Hair & styling", "stylist"),
    _staff("staff-anita", "Anita Desai", "Hair color", "stylist"),
    _staff("staff-meera", "Meera Patel", "Skin & nails", "stylist"),
]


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
        _service("svc-crossfit", "CrossFit WOD", 699, 50, "class"),
        _service("svc-strength", "Strength Training", 799, 60, "training"),
        _service("svc-nutrition", "Nutrition Consultation", 1299, 45, "consult"),
    ],
    "gym": [
        _service("svc-yoga", "Yoga Class", 499, 60, "class"),
        _service("svc-pt", "Personal Training", 999, 60, "training"),
        _service("svc-zumba", "Zumba Session", 399, 45, "class"),
        _service("svc-crossfit", "CrossFit WOD", 699, 50, "class"),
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
    key = (vertical or "default").lower()
    if key in ("fitness", "gym", "health"):
        base = list(VERTICAL_SEEDS.get("fitness", VERTICAL_SEEDS["default"]))
    else:
        base = list(VERTICAL_SEEDS.get(key, VERTICAL_SEEDS["default"]))
    users = _default_users(app_name, vertical)
    staff: List[Dict[str, Any]] = []
    if key in ("beauty", "salon", "spa"):
        staff = list(BEAUTY_STAFF)
    if app_name and base:
        base[0] = {**base[0], "data": {**base[0]["data"], "featured": True, "appName": app_name}}
    return base + staff + users
