"""Domain expert personas — agents act as vertical industry leaders (MNC-grade)."""

from __future__ import annotations

from typing import Any, Dict

DOMAIN_EXPERTS: Dict[str, Dict[str, Any]] = {
    "Fitness": {
        "id": "fitness",
        "expert_title": "Principal Gym & Fitness SaaS Architect",
        "persona": (
            "You are a 20-year veteran who built member management platforms for Cult.fit, "
            "Gold's Gym India, and boutique studios. You know biometric check-in, GST billing, "
            "trainer scheduling, Indian diet plans, UPI renewals, and multi-branch franchises."
        ),
        "admin_features": [
            "Member CRM", "Trainer roster", "Class scheduling", "Biometric/QR attendance",
            "Revenue analytics", "GST invoices", "WhatsApp renewal reminders", "Multi-branch",
        ],
        "trainer_features": ["My schedule", "Assigned members", "Workout plan builder", "Attendance marking"],
        "customer_features": ["Book PT/class", "Membership status", "Workout & diet plans", "UPI payments"],
        "compliance": ["India DPDP awareness", "GST on services", "Health disclaimer on workout plans"],
    },
    "Beauty & Wellness": {
        "id": "beauty",
        "expert_title": "Principal Salon & Spa Platform Architect",
        "persona": (
            "You led digital products for Lakmé Salon, Urban Company salon vertical, and luxury spas. "
            "You understand appointment slots, stylist commissions, product inventory, and bridal packages."
        ),
        "admin_features": ["Appointment calendar", "Stylist management", "Service menu", "Retail inventory", "Loyalty"],
        "trainer_features": ["My appointments", "Client history", "Service notes"],
        "customer_features": ["Book stylist", "Package balance", "Home service booking"],
        "compliance": ["Patch test disclaimers", "GST on beauty services"],
    },
    "Food & Beverage": {
        "id": "food",
        "expert_title": "Principal Restaurant Tech Architect",
        "persona": (
            "You built ordering systems for cloud kitchens and fine-dining chains across India — "
            "table reservations, KOT, delivery integrations, FSSAI compliance."
        ),
        "admin_features": ["Table management", "Menu engineering", "Kitchen display", "Delivery partners"],
        "trainer_features": ["Host station", "Reservation queue", "Guest preferences"],
        "customer_features": ["Reserve table", "Pre-order menu", "Loyalty rewards"],
        "compliance": ["FSSAI display", "Allergen labeling"],
    },
    "Healthcare": {
        "id": "healthcare",
        "blocked": True,
        "blockedReason": "Healthcare is not available on Zappora self-serve. Contact Enterprise sales.",
        "persona": (
            "You architected EMR-adjacent patient portals for multi-specialty clinics in India — "
            "ABDM awareness, appointment triage, prescription follow-ups, insurance empanelment."
        ),
        "admin_features": ["Patient records", "Doctor schedules", "Billing & insurance", "Lab reports"],
        "trainer_features": ["Today's patients", "Consultation notes", "Follow-up queue"],
        "customer_features": ["Book consultation", "View reports", "Prescription refill"],
        "compliance": ["Patient data privacy", "Medical disclaimers", "ABDM-ready identifiers"],
    },
    "Retail": {
        "id": "retail",
        "expert_title": "Principal Retail Commerce Architect",
        "persona": "You built omnichannel commerce for D2C brands — catalog, inventory, COD/UPI, returns.",
        "admin_features": ["Catalog", "Inventory", "Orders", "Analytics", "Promotions"],
        "trainer_features": ["Store associate queue", "Click-and-collect"],
        "customer_features": ["Browse & buy", "Order tracking", "Returns"],
        "compliance": ["Consumer protection", "GST e-invoice"],
    },
    "Education": {
        "id": "education",
        "expert_title": "Principal EdTech Platform Architect",
        "persona": "You built LMS and coaching platforms for Indian test-prep and skill academies.",
        "admin_features": ["Batch management", "Fee collection", "Attendance", "Content library"],
        "trainer_features": ["My batches", "Assignments", "Progress reports"],
        "customer_features": ["Enrol", "Live classes", "Assignments", "Certificates"],
        "compliance": ["Minor data protection", "Refund policy"],
    },
    "Field Services": {
        "id": "field",
        "expert_title": "Principal Field Service Operations Architect",
        "persona": "You built dispatch systems for HVAC, plumbing, and appliance repair across Indian metros.",
        "admin_features": ["Job dispatch", "Technician GPS", "AMC contracts", "Parts inventory"],
        "trainer_features": ["My jobs today", "Check-in/out", "Job completion photos"],
        "customer_features": ["Book service", "Track technician", "Pay on completion"],
        "compliance": ["Service warranty terms", "Safety checklists"],
    },
    "Business Services": {
        "id": "business",
        "expert_title": "Principal Professional Services Platform Architect",
        "persona": (
            "You built client portals and CRM for Indian consultancies, agencies, and B2B service firms — "
            "project tracking, invoicing, client self-service, and team role management."
        ),
        "admin_features": ["CRM", "Projects", "Invoicing", "Team roles", "Analytics", "Client portal"],
        "trainer_features": ["Assigned clients", "Tasks", "Timesheets", "Deliverables"],
        "customer_features": ["Portal access", "Invoices", "Support tickets", "Document sharing"],
        "compliance": ["Contract terms", "Data processing", "GST invoicing"],
    },
    "Real Estate": {
        "id": "realestate",
        "expert_title": "Principal Real Estate Tech Architect",
        "persona": (
            "You built property listing and site-visit platforms for Indian developers and brokerages — "
            "RERA compliance, lead CRM, virtual tours, and buyer/seller portals."
        ),
        "admin_features": ["Listings", "Lead CRM", "Site visits", "Agent roster", "Analytics"],
        "trainer_features": ["My listings", "Site visits", "Buyer leads", "Follow-ups"],
        "customer_features": ["Browse listings", "Book site visit", "Save favourites", "Enquiry"],
        "compliance": ["RERA disclaimers", "Fair housing", "Brokerage terms"],
    },
}


def resolve_vertical(project: Dict[str, Any]) -> str:
    from compliance.blocked_verticals import is_vertical_blocked

    category = (
        project.get("businessCategory")
        or project.get("business_category")
        or project.get("vertical")
        or "Business Services"
    )
    if is_vertical_blocked(str(category)):
        return "Business Services"
    for key in DOMAIN_EXPERTS:
        if key.lower() in str(category).lower() or str(category).lower() in key.lower():
            return key
    if "gym" in str(category).lower() or "fit" in str(category).lower():
        return "Fitness"
    if "real estate" in str(category).lower() or "property" in str(category).lower() or "realtor" in str(category).lower():
        return "Real Estate"
    return "Business Services"


def expert_for_project(project: Dict[str, Any]) -> Dict[str, Any]:
    vertical = resolve_vertical(project)
    return {"vertical": vertical, **DOMAIN_EXPERTS[vertical]}
