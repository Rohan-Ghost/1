"""Per-vertical production smoke tests — run after tenant provision."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from sf2.feature_quality_gate import _get_json, _post_json


def _vertical_from_ir(ir: Dict[str, Any], tenant_config: Dict[str, Any] | None) -> str:
    cfg = tenant_config or {}
    compliance = ir.get("compliance") or cfg.get("compliance") or {}
    category = (
        compliance.get("vertical")
        or cfg.get("vertical")
        or ir.get("businessCategory")
        or ir.get("business_category")
        or ""
    )
    prompt = str(ir.get("prompt") or cfg.get("prompt") or "")
    from compliance.domain_packs import classify_vertical

    return classify_vertical(prompt, str(category))


def validate_booking_catalog_vertical(base: str, api_key: str) -> Tuple[List[str], List[str]]:
    """Beauty, fitness, and professional-services tenants: catalog + booking smoke."""
    issues: List[str] = []
    warnings: List[str] = []
    h = _headers(api_key)
    svc_status, svc_body = _get_json(f"{base}/services", h)
    if svc_status != 200:
        issues.append(f"Services catalog failed: HTTP {svc_status}")
    elif not (svc_body.get("services") or []):
        issues.append("No seeded services — admin catalog and public site will be empty")
    pkg_status, pkg_body = _get_json(f"{base}/packages", h)
    if pkg_status == 404:
        warnings.append("Packages API missing — membership plans not API-backed")
    elif pkg_status == 200 and not (pkg_body.get("packages") or []):
        warnings.append("No PACKAGE entities — run backfill or redeploy seed")
    book_status, book_body = _post_json(
        f"{base}/bookings",
        {"serviceName": "Quality Gate Booking", "customer": "Gate Test", "amount": 499, "status": "pending"},
        h,
    )
    if book_status not in (200, 201):
        issues.append(f"Booking create failed: HTTP {book_status}")
    elif not (book_body.get("id") or book_body.get("bookingId")):
        warnings.append("Booking created without id in response")
    return issues, warnings


def _headers(api_key: str) -> Dict[str, str]:
    return {"X-Tenant-Api-Key": api_key} if api_key else {}


def validate_feed_api(base: str) -> Tuple[List[str], List[str]]:
    """Feed-first apps: public GET /feed must return ranked activity items."""
    issues: List[str] = []
    warnings: List[str] = []
    status, body = _get_json(f"{base}/feed", {})
    if status != 200:
        issues.append(f"Activity feed failed: HTTP {status}")
        return issues, warnings
    if not isinstance(body.get("items"), list):
        issues.append("Feed response missing items[]")
    elif not body.get("items"):
        warnings.append("Feed returned zero items")
    return issues, warnings


def validate_food_vertical(base: str, api_key: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    h = _headers(api_key)
    status, body = _post_json(
        f"{base}/orders",
        {"items": [{"name": "Quality Gate Thali", "price": 299, "qty": 1}], "table": "T1"},
        h,
    )
    if status not in (200, 201):
        issues.append(f"Food order create failed: HTTP {status}")
        return issues, warnings
    order_id = body.get("orderId") or body.get("id") or ""
    if not order_id:
        warnings.append("Food order created but no orderId returned")
        return issues, warnings
    k_status, _ = _post_json(f"{base}/kitchen/{order_id}", {"kitchenStatus": "preparing"}, h)
    if k_status not in (200, 201):
        issues.append(f"Food kitchen update failed: HTTP {k_status}")
    return issues, warnings


def validate_retail_vertical(
    base: str,
    api_key: str,
    tenant_config: Dict[str, Any] | None = None,
) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    h = _headers(api_key)
    status, _ = _post_json(
        f"{base}/cart",
        {"sku": "SKU-QG01", "name": "Gate Test Tee", "price": 499, "qty": 1},
        h,
    )
    if status not in (200, 201):
        issues.append(f"Retail cart add failed: HTTP {status}")
        return issues, warnings
    co_status, co_body = _post_json(f"{base}/cart/checkout", {"customerId": "guest"}, h)
    if co_status not in (200, 201):
        issues.append(f"Retail checkout failed: HTTP {co_status}")
    elif not co_body.get("orderId"):
        warnings.append("Retail checkout succeeded without orderId")
    cfg = tenant_config or {}
    plan = str(cfg.get("plan_id") or cfg.get("planId") or "launch").lower()
    modules = cfg.get("modules") or {}
    inventory_entitled = plan == "scale" or bool(modules.get("inventory"))
    inv_status, inv_body = _get_json(f"{base}/inventory", h)
    if inventory_entitled:
        if inv_status != 200:
            issues.append(f"Retail inventory list failed: HTTP {inv_status}")
        elif not (inv_body.get("inventory") or []):
            warnings.append("Scale retail tenant has no INVENTORY seeds — backfill retail stock")
    elif inv_status == 403:
        warnings.append("Inventory correctly gated off Launch/Growth (Scale plan includes stock module)")
    return issues, warnings


def validate_education_vertical(base: str, api_key: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    h = _headers(api_key)
    status, body = _post_json(
        f"{base}/enrollments",
        {"studentName": "Gate Test Student", "email": "gate@zappora.co", "courseId": "svc-batch"},
        h,
    )
    if status not in (200, 201):
        issues.append(f"Education enrollment failed: HTTP {status}")
    elif not body.get("enrollmentId") and not body.get("id"):
        issues.append("Education enrollment missing enrollmentId")
    return issues, []


def validate_field_vertical(
    base: str,
    api_key: str,
    tenant_config: Dict[str, Any] | None = None,
) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    h = _headers(api_key)
    status, body = _post_json(
        f"{base}/jobs",
        {"serviceType": "Inspection", "address": "Gate Test Site, Mumbai"},
        h,
    )
    if status not in (200, 201):
        issues.append(f"Field job create failed: HTTP {status}")
        return issues, warnings
    job_id = body.get("jobId") or body.get("id") or ""
    if job_id:
        d_status, _ = _post_json(f"{base}/jobs/dispatch/{job_id}", {"technicianId": "tech-1"}, h)
        if d_status not in (200, 201):
            issues.append(f"Field dispatch failed: HTTP {d_status}")
    cfg = tenant_config or {}
    plan = str(cfg.get("plan_id") or cfg.get("planId") or "launch").lower()
    modules = cfg.get("modules") or {}
    if plan == "scale" or modules.get("maps"):
        map_status, map_body = _post_json(
            f"{base}/maps",
            {"query": "Bandra West, Mumbai"},
            h,
        )
        if map_status == 403:
            warnings.append("Maps module gated — expected on Launch/Growth without maps entitlement")
        elif map_status not in (200, 201):
            warnings.append(f"Maps geocode smoke returned HTTP {map_status}")
        elif not (map_body.get("results") or map_body.get("place") or map_body.get("label")):
            warnings.append("Maps API responded without place results (check Amazon Location config)")
    return issues, warnings


def validate_healthcare_vertical(base: str, api_key: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    h = _headers(api_key)
    status, body = _post_json(
        f"{base}/consent",
        {"patientName": "Gate Test Patient", "consentGiven": True, "purpose": "treatment"},
        h,
    )
    if status not in (200, 201):
        issues.append(f"Healthcare consent failed: HTTP {status}")
    elif not body.get("consentId") and not body.get("id"):
        issues.append("Healthcare consent missing consentId")
    pat_status, pat_body = _post_json(
        f"{base}/patients",
        {"name": "Gate Test Patient", "email": "patient@zappora.co", "phone": "+910000000000"},
        h,
    )
    if pat_status not in (200, 201):
        issues.append(f"Healthcare patient create failed: HTTP {pat_status}")
        return issues, warnings
    patient_id = pat_body.get("patientId") or pat_body.get("id") or ""
    if not patient_id:
        warnings.append("Healthcare patient created without patientId")
        return issues, warnings
    enc_status, enc_body = _post_json(
        f"{base}/encounters",
        {
            "patientId": patient_id,
            "encounterType": "consultation",
            "chiefComplaint": "Quality gate checkup",
            "clinicalNotes": "Gate test encounter",
        },
        h,
    )
    if enc_status not in (200, 201):
        issues.append(f"Healthcare encounter create failed: HTTP {enc_status}")
    elif not enc_body.get("encounterId") and not enc_body.get("id"):
        issues.append("Healthcare encounter missing encounterId")
    baa_status, baa_body = _get_json(f"{base}/baa", h)
    if baa_status != 200:
        warnings.append(f"Healthcare BAA status unavailable: HTTP {baa_status}")
    elif baa_body.get("hipaaCertified"):
        issues.append("Healthcare BAA must not claim HIPAA certification")
    return issues, warnings


def validate_real_estate_vertical(base: str, api_key: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    h = _headers(api_key)
    lead_status, _ = _post_json(
        f"{base}/crm/leads",
        {"name": "Gate Buyer", "email": "buyer@zappora.co", "source": "quality-gate"},
        h,
    )
    if lead_status not in (200, 201):
        issues.append(f"Real estate CRM lead failed: HTTP {lead_status}")
    book_status, _ = _post_json(
        f"{base}/bookings",
        {"serviceName": "Site Visit", "customer": "Gate Buyer", "amount": 0, "status": "pending"},
        h,
    )
    if book_status not in (200, 201):
        issues.append(f"Real estate site visit booking failed: HTTP {book_status}")
    return issues, []


VERTICAL_VALIDATORS = {
    "beauty": validate_booking_catalog_vertical,
    "salon": validate_booking_catalog_vertical,
    "spa": validate_booking_catalog_vertical,
    "fitness": validate_booking_catalog_vertical,
    "gym": validate_booking_catalog_vertical,
    "business": validate_booking_catalog_vertical,
    "services": validate_booking_catalog_vertical,
    "allowed": validate_booking_catalog_vertical,
    "food": validate_food_vertical,
    "restaurant": validate_food_vertical,
    "retail": validate_retail_vertical,
    "education": validate_education_vertical,
    "field": validate_field_vertical,
    "field_services": validate_field_vertical,
    "healthcare": validate_healthcare_vertical,
    "clinic": validate_healthcare_vertical,
    "real_estate": validate_real_estate_vertical,
    "realestate": validate_real_estate_vertical,
}


def validate_vertical_features(
    api_url: str,
    api_key: str,
    *,
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any] | None = None,
) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """Run vertical-specific smoke after generic feature gate."""
    vertical = _vertical_from_ir(ir, tenant_config)
    base = (api_url or "").rstrip("/")
    checks: Dict[str, Any] = {"vertical": vertical, "ran": False}
    if not base or not api_key:
        return ["Vertical gate skipped: missing api_url or api_key"], [], checks
    feed_issues, feed_warnings = validate_feed_api(base)
    issues: List[str] = list(feed_issues)
    warnings: List[str] = list(feed_warnings)
    validator = VERTICAL_VALIDATORS.get(vertical)
    if not validator:
        checks["ran"] = bool(feed_issues or feed_warnings or not feed_issues)
        checks["reason"] = "no_vertical_validator"
        if issues:
            checks["passed"] = False
            return issues, warnings + [f"No vertical smoke for '{vertical}' (booking-only vertical)"], checks
        return [], warnings + [f"No vertical smoke for '{vertical}' (booking-only vertical)"], checks
    import inspect

    params = list(inspect.signature(validator).parameters.keys())
    if len(params) >= 3:
        v_issues, v_warnings = validator(base, api_key, tenant_config)
    else:
        v_issues, v_warnings = validator(base, api_key)
    issues.extend(v_issues)
    warnings.extend(v_warnings)
    checks["ran"] = True
    checks["passed"] = not issues
    return issues, warnings, checks
