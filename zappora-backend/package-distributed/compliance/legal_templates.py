"""Industry-standard legal copy per vertical (web + mobile store compliance)."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

# Supported verticals only — finance, government, gaming are not offered.

LEGAL_VERTICAL_ALIASES = {
    "beauty": "beauty",
    "salon": "beauty",
    "spa": "beauty",
    "fitness": "fitness",
    "gym": "fitness",
    "food": "food",
    "restaurant": "food",
    "cafe": "food",
    "retail": "retail",
    "shop": "retail",
    "education": "education",
    "coaching": "education",
    "field": "field",
    "hvac": "field",
    "business": "business",
    "services": "business",
    "healthcare": "healthcare",
    "clinic": "healthcare",
    "medical": "healthcare",
    "real_estate": "real_estate",
    "realestate": "real_estate",
    "property": "real_estate",
}


def normalize_legal_vertical(vertical: str = "", category: str = "") -> str:
    raw = (vertical or category or "business").lower().strip()
    raw = raw.replace("&", "and").replace("  ", " ")
    if "beauty" in raw or "wellness" in raw or "salon" in raw:
        return "beauty"
    if "food" in raw or "beverage" in raw or "restaurant" in raw:
        return "food"
    if "fitness" in raw or "gym" in raw:
        return "fitness"
    if "retail" in raw:
        return "retail"
    if "education" in raw:
        return "education"
    if "field" in raw:
        return "field"
    if "health" in raw or "clinic" in raw or "medical" in raw:
        return "healthcare"
    if "real estate" in raw or "property" in raw:
        return "real_estate"
    if "professional" in raw or "business" in raw or "consult" in raw:
        return "business"
    return LEGAL_VERTICAL_ALIASES.get(raw.replace(" ", "_"), "business")


def _base_privacy(company: str, phone: str, address: str) -> List[str]:
    contact = f"{phone}. Address: {address}" if address else phone
    return [
        f"{company} ('we', 'us') processes personal data to provide booking, ordering, and customer support services.",
        "Data collected may include name, phone, email, booking history, payment references, and device identifiers for push notifications.",
        "We store data on AWS (DynamoDB, S3) with encryption at rest and in transit. Access is restricted by role-based controls.",
        "We do not sell personal data. Service providers (Razorpay for payments, AWS for hosting) process data under contract.",
        f"Data subject rights (access, correction, deletion) may be requested at {contact}.",
        "We retain records as required for tax, fraud prevention, and legal obligations, then delete or anonymize per policy.",
    ]


def _base_terms(app_name: str, company: str, phone: str) -> List[str]:
    return [
        f"These Terms of Service ('Terms') govern use of {app_name} operated by {company}.",
        "By creating an account, booking, or placing an order you accept these Terms and our Privacy Policy.",
        "You must provide accurate information and keep credentials secure. Misuse, fraud, or abuse may result in suspension.",
        "Prices, availability, and service descriptions are subject to change. Confirmed bookings/orders are binding per checkout terms.",
        "Cancellation and refund rules are shown at checkout and in the Refund Policy. Statutory consumer rights under Indian law apply.",
        f"Support: {phone}. Governing law: India. Disputes subject to courts at the business's registered location.",
    ]


def _base_refund(app_name: str) -> List[str]:
    return [
        f"Refund and cancellation terms for {app_name}:",
        "Prepaid amounts are refundable per the cancellation window shown at booking/checkout.",
        "No-shows or late cancellations may forfeit deposits as disclosed before payment.",
        "Service quality issues should be reported within 48 hours for review.",
        "Payment reversals are processed to the original payment method within 5–10 business days where applicable.",
    ]


VERTICAL_PRIVACY_ADDENDA: Dict[str, List[str]] = {
    "beauty": [
        "Appointment and patch-test records may be retained for allergy and safety compliance.",
    ],
    "fitness": [
        "Health-related information you provide (injuries, goals) is used only to deliver training services safely.",
    ],
    "food": [
        "Dietary preferences and allergy notes are stored to fulfil orders safely and are not used for marketing without consent.",
    ],
    "retail": [
        "Shipping addresses and order history are retained for fulfilment, returns, and warranty support.",
    ],
    "education": [
        "Student progress and attendance data are used for course delivery and certification only.",
    ],
    "field": [
        "Job site addresses and access instructions are shared only with assigned technicians.",
    ],
    "healthcare": [
        "Protected health information is handled with minimum necessary access, audit logging, and encryption.",
        "Clinical notes are retained per applicable medical record retention guidelines.",
        "You may request access to your health records subject to identity verification.",
    ],
    "real_estate": [
        "Property inquiry and KYC documents are used solely for transaction facilitation and regulatory compliance.",
    ],
    "business": [
        "Consultation notes and CRM data are confidential between you and our team.",
    ],
}


VERTICAL_TERMS_ADDENDA: Dict[str, List[str]] = {
    "beauty": ["Patch tests may be required before chemical services. Results must be disclosed accurately."],
    "fitness": ["Participation in physical activity is at your own risk; disclose medical conditions to staff."],
    "food": ["Menu items may contain allergens; inform staff of allergies before ordering."],
    "retail": ["Product warranties follow manufacturer terms unless otherwise stated at purchase."],
    "education": ["Course fees and batch transfers follow the academy schedule published at enrollment."],
    "field": ["On-site access, permits, and safety conditions are the customer's responsibility unless contracted."],
    "healthcare": [
        "This app does not replace emergency care. Call emergency services for urgent medical situations.",
        "Teleconsultation has limitations; in-person examination may be required.",
    ],
    "real_estate": [
        "Listings are indicative; site visits and legal due diligence are the buyer's responsibility.",
        "Brokerage and stamp duty fees apply as disclosed in the sale agreement.",
    ],
    "business": ["Professional advice is informational; formal engagements require a signed statement of work."],
}


def legal_content_for_vertical(
    *,
    vertical: str = "",
    category: str = "",
    app_name: str,
    company: str,
    phone: str,
    address: str = "",
) -> Dict[str, List[str]]:
    """Return privacy, terms, and refund paragraph lists for a vertical."""
    key = normalize_legal_vertical(vertical, category)
    privacy = _base_privacy(company, phone, address) + VERTICAL_PRIVACY_ADDENDA.get(key, [])
    terms = _base_terms(app_name, company, phone) + VERTICAL_TERMS_ADDENDA.get(key, [])
    refund = _base_refund(app_name)
    if key == "food":
        refund.append("Kitchen preparation begins after order confirmation; cancellations after prep may not be refundable.")
    if key == "retail":
        refund.append("Return window and condition requirements are shown on the product page and order confirmation.")
    if key == "healthcare":
        refund.append("Consultation fees are non-refundable for completed visits unless required by applicable healthcare regulations.")
    return {"privacy": privacy, "terms": terms, "refund": refund, "vertical": key}
