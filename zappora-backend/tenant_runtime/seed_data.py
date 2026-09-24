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


def _package(
    entity_id: str,
    name: str,
    price: int,
    plan_id: str,
    period_label: str,
    features: List[str],
    *,
    popular: bool = False,
) -> Dict[str, Any]:
    return {
        "entity_type": "PACKAGE",
        "entity_id": entity_id,
        "data": {
            "name": name,
            "price": price,
            "planId": plan_id,
            "periodLabel": period_label,
            "features": features,
            "popular": popular,
            "currency": "INR",
            "active": True,
        },
    }


def _inventory(entity_id: str, sku: str, name: str, qty: int, price: int) -> Dict[str, Any]:
    return {
        "entity_type": "INVENTORY",
        "entity_id": entity_id,
        "data": {
            "sku": sku,
            "name": name,
            "quantity": qty,
            "reorderLevel": 5,
            "price": price,
            "unit": "unit",
            "location": "main",
        },
    }


def _default_users(app_name: str, vertical: str = "fitness") -> List[Dict[str, Any]]:
    slug = _slugify(app_name)
    key = (vertical or "fitness").lower()
    if key in ("beauty", "salon", "spa"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Salon Owner", "admin", "Admin@123"),
            _user("user-trainer", f"stylist@{slug}.in", "Lead Stylist", "trainer", "Trainer@123"),
            _user("user-member", f"client@{slug}.in", "Demo Client", "customer", "Member@123"),
        ]
    if key in ("food", "restaurant", "cafe", "f&b", "fnb"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Restaurant Owner", "admin", "Admin@123"),
            _user("user-trainer", f"host@{slug}.in", "Floor Host", "trainer", "Trainer@123"),
            _user("user-member", f"guest@{slug}.in", "Demo Guest", "customer", "Member@123"),
        ]
    if key == "retail":
        return [
            _user("user-admin", f"admin@{slug}.in", "Store Owner", "admin", "Admin@123"),
            _user("user-trainer", f"staff@{slug}.in", "Sales Associate", "trainer", "Trainer@123"),
            _user("user-member", f"shopper@{slug}.in", "Demo Shopper", "customer", "Member@123"),
        ]
    if key in ("education", "school", "academy", "lms"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Academy Director", "admin", "Admin@123"),
            _user("user-trainer", f"coach@{slug}.in", "Lead Instructor", "trainer", "Trainer@123"),
            _user("user-member", f"student@{slug}.in", "Demo Student", "customer", "Member@123"),
        ]
    if key in ("field", "field services", "hvac", "plumbing"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Operations Manager", "admin", "Admin@123"),
            _user("user-trainer", f"tech@{slug}.in", "Field Technician", "trainer", "Trainer@123"),
            _user("user-member", f"customer@{slug}.in", "Demo Customer", "customer", "Member@123"),
        ]
    if key in ("real_estate", "realestate", "property"):
        return [
            _user("user-admin", f"admin@{slug}.in", "Broker Owner", "admin", "Admin@123"),
            _user("user-trainer", f"agent@{slug}.in", "Sales Agent", "trainer", "Trainer@123"),
            _user("user-member", f"buyer@{slug}.in", "Demo Buyer", "customer", "Member@123"),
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

FITNESS_STAFF = [
    _staff("staff-arjun", "Arjun Mehta", "Strength & conditioning", "trainer"),
    _staff("staff-neha", "Neha Kapoor", "Yoga & mobility", "trainer"),
    _staff("staff-rahul", "Rahul Singh", "HIIT & cardio", "trainer"),
]


VERTICAL_PACKAGES: Dict[str, List[Dict[str, Any]]] = {
    "beauty": [
        _package(
            "pkg-starter",
            "Glow Starter",
            999,
            "starter",
            " Per visit",
            ["Haircut & blow dry", "Basic facial", "Online booking"],
        ),
        _package(
            "pkg-pro",
            "Radiance Pro",
            2499,
            "pro",
            "/month",
            ["2 premium services", "Priority slots", "10% retail off"],
            popular=True,
        ),
        _package(
            "pkg-enterprise",
            "Bridal Elite",
            24999,
            "enterprise",
            "/package",
            ["Pre-wedding trials", "Bridal hair & makeup", "Dedicated stylist"],
        ),
    ],
    "fitness": [
        _package("pkg-starter", "Starter", 999, "starter", "/month", ["Gym access", "Group classes", "UPI payments"]),
        _package("pkg-pro", "Pro", 2499, "pro", "/month", ["PT sessions", "Nutrition plan", "Priority booking"], popular=True),
        _package("pkg-enterprise", "Enterprise", 5999, "enterprise", "/month", ["Unlimited classes", "Multi-branch", "API access"]),
    ],
    "food": [
        _package("pkg-starter", "Dine-in", 499, "starter", " per cover", ["Table booking", "Chef specials"]),
        _package("pkg-pro", "Chef's Table", 1499, "pro", " per guest", ["Tasting menu", "Priority seating"], popular=True),
        _package("pkg-enterprise", "Private dining", 9999, "enterprise", " event", ["Custom menu", "Dedicated host"]),
    ],
    "retail": [
        _package("pkg-starter", "Shopper", 0, "starter", "", ["Free delivery over ₹999", "Member pricing"]),
        _package("pkg-pro", "Style Club", 499, "pro", "/month", ["10% off catalog", "Early sale access"], popular=True),
        _package("pkg-enterprise", "VIP Wholesale", 4999, "enterprise", "/year", ["Bulk pricing", "Dedicated associate"]),
    ],
    "education": [
        _package("pkg-starter", "Trial learner", 0, "starter", "", ["1 trial class", "Community access"]),
        _package("pkg-pro", "Monthly batch", 2999, "pro", "/month", ["Live classes", "Assignments"], popular=True),
        _package("pkg-enterprise", "Certification track", 14999, "enterprise", "/course", ["Exam prep", "1:1 mentor"]),
    ],
    "field": [
        _package("pkg-starter", "Pay per visit", 799, "starter", "/visit", ["Standard SLA", "Digital invoice"]),
        _package("pkg-pro", "Home care AMC", 4999, "pro", "/year", ["2 preventive visits", "Priority dispatch"], popular=True),
        _package("pkg-enterprise", "Enterprise SLA", 24999, "enterprise", "/year", ["24×7 dispatch", "Multi-site"]),
    ],
    "real_estate": [
        _package("pkg-starter", "Buyer assist", 0, "starter", "", ["Site visits", "Listing alerts"]),
        _package("pkg-pro", "Premium buyer", 9999, "pro", "/engagement", ["Dedicated agent", "Negotiation support"], popular=True),
        _package("pkg-enterprise", "Developer tie-up", 49999, "enterprise", "/project", ["Bulk inventory", "CRM access"]),
    ],
    "business": [
        _package("pkg-starter", "Starter advisory", 999, "starter", "/session", ["Discovery call", "Action plan"]),
        _package("pkg-pro", "Growth retainer", 24999, "pro", "/month", ["Weekly sync", "Dashboards"], popular=True),
        _package("pkg-enterprise", "Transformation", 99999, "enterprise", "/program", ["Workshops", "Change management"]),
    ],
}

VERTICAL_SEEDS: Dict[str, List[Dict[str, Any]]] = {
    "beauty": [
        _service("svc-haircut", "Signature haircut & style", 899, 45, "hair"),
        _service("svc-keratin", "Keratin smoothing treatment", 3499, 120, "hair"),
        _service("svc-bridal", "Bridal makeup trial", 2499, 90, "makeup"),
        _service("svc-facial", "Luxury spa facial", 1799, 60, "skin"),
        _service("svc-manicure", "Manicure & gel finish", 699, 40, "nails"),
        _service("svc-color", "Hair colour & highlights", 2199, 90, "hair"),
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
        _service("svc-try", "Try at Home", 199, 30, "retail"),
        _service("svc-gift", "Gift Wrapping", 149, 15, "retail"),
        _inventory("inv-shirt", "SKU-TSH01", "Classic Cotton Tee", 48, 899),
        _inventory("inv-jeans", "SKU-JNS01", "Slim Fit Jeans", 32, 1499),
        _inventory("inv-sneaker", "SKU-SNK01", "Urban Sneakers", 20, 2499),
    ],
    "food": [
        _service("svc-table", "Table Reservation", 0, 90, "dining"),
        _service("svc-chef", "Chef's Tasting Menu", 1499, 120, "dining"),
        _service("svc-brunch", "Weekend Brunch", 799, 90, "dining"),
        _service("svc-takeaway", "Takeaway Order", 499, 30, "takeaway"),
        _service("svc-kot", "Kitchen Order (KOT)", 0, 20, "kitchen"),
    ],
    "education": [
        _service("svc-trial", "Trial Class", 0, 60, "class"),
        _service("svc-batch", "Monthly Batch", 2999, 0, "course"),
        _service("svc-coaching", "1:1 Coaching", 999, 60, "coaching"),
        _service("svc-cert", "Certification Program", 4999, 0, "course"),
    ],
    "field": [
        _service("svc-inspect", "Site Inspection", 499, 45, "service"),
        _service("svc-repair", "Standard Repair", 799, 90, "service"),
        _service("svc-amc", "AMC Visit", 0, 60, "amc"),
        _service("svc-emergency", "Emergency Dispatch", 1299, 60, "dispatch"),
    ],
    "business": [
        _service("svc-consult", "Business Consultation", 999, 45, "consult"),
        _service("svc-audit", "Process Audit", 4999, 120, "consult"),
    ],
    "healthcare": [
        _service("svc-consult", "General Consultation", 799, 30, "consult"),
        _service("svc-followup", "Follow-up Visit", 499, 20, "consult"),
        _service("svc-lab", "Lab Report Review", 399, 15, "diagnostics"),
        _service("svc-vaccine", "Vaccination", 599, 15, "preventive"),
    ],
    "real_estate": [
        _service("svc-visit", "Property Site Visit", 0, 60, "listing"),
        _service("svc-broker", "Brokerage Consultation", 999, 45, "consult"),
        _service("svc-valuation", "Property Valuation", 2499, 90, "consult"),
    ],
    "default": [
        _service("svc-consult", "Consultation", 499, 30, "general"),
        _service("svc-premium", "Premium Service", 999, 60, "general"),
    ],
}


def seeds_for_vertical(vertical: str, app_name: str, owner_email: str = "") -> List[Dict[str, Any]]:
    key = (vertical or "default").lower()
    if key in ("fitness", "gym", "health"):
        base = list(VERTICAL_SEEDS.get("fitness", VERTICAL_SEEDS["default"]))
    elif key in ("food", "restaurant", "cafe", "f&b", "fnb"):
        base = list(VERTICAL_SEEDS.get("food", VERTICAL_SEEDS["default"]))
    elif key in ("education", "edtech", "coaching", "academy"):
        base = list(VERTICAL_SEEDS.get("education", VERTICAL_SEEDS["default"]))
    elif key in ("field", "field_services", "hvac", "plumbing"):
        base = list(VERTICAL_SEEDS.get("field", VERTICAL_SEEDS["default"]))
    elif key in ("business", "services", "b2b", "consulting"):
        base = list(VERTICAL_SEEDS.get("business", VERTICAL_SEEDS["default"]))
    elif key in ("healthcare", "clinic", "medical"):
        base = list(VERTICAL_SEEDS.get("healthcare", VERTICAL_SEEDS["default"]))
    elif key in ("real_estate", "realestate", "property"):
        base = list(VERTICAL_SEEDS.get("real_estate", VERTICAL_SEEDS["default"]))
    else:
        base = list(VERTICAL_SEEDS.get(key, VERTICAL_SEEDS["default"]))
    users = _default_users(app_name, vertical)
    owner = (owner_email or "").strip().lower()
    if owner:
        for user in users:
            if (user.get("data") or {}).get("role") == "admin":
                user["data"] = {**user["data"], "email": owner}
    staff: List[Dict[str, Any]] = []
    if key in ("beauty", "salon", "spa"):
        staff = list(BEAUTY_STAFF)
    elif key in ("fitness", "gym", "health"):
        staff = list(FITNESS_STAFF)
    packages: List[Dict[str, Any]] = []
    if key in ("beauty", "salon", "spa"):
        packages = list(VERTICAL_PACKAGES.get("beauty", []))
    elif key in ("fitness", "gym", "health"):
        packages = list(VERTICAL_PACKAGES.get("fitness", []))
    elif key in ("food", "restaurant", "cafe", "f&b", "fnb"):
        packages = list(VERTICAL_PACKAGES.get("food", []))
    elif key in ("retail", "shop", "store", "ecommerce"):
        packages = list(VERTICAL_PACKAGES.get("retail", []))
    elif key in ("education", "edtech", "coaching", "academy"):
        packages = list(VERTICAL_PACKAGES.get("education", []))
    elif key in ("field", "field_services", "hvac", "plumbing"):
        packages = list(VERTICAL_PACKAGES.get("field", []))
    elif key in ("real_estate", "realestate", "property"):
        packages = list(VERTICAL_PACKAGES.get("real_estate", []))
    elif key in ("business", "services", "b2b", "consulting"):
        packages = list(VERTICAL_PACKAGES.get("business", []))
    if app_name and base:
        base[0] = {**base[0], "data": {**base[0]["data"], "featured": True, "appName": app_name}}
    return base + packages + staff + users
