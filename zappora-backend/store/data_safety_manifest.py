"""Generate Google Play Data Safety and Apple App Privacy manifests from deploy IR."""

from __future__ import annotations

from typing import Any, Dict, List


def _features(ir: Dict[str, Any]) -> List[str]:
    return [str(f).lower() for f in (ir.get("features") or [])]


def generate_play_data_safety(ir: Dict[str, Any]) -> Dict[str, Any]:
    """Play Console Data Safety form helper — maps actual app behavior."""
    features = _features(ir)
    vertical = (ir.get("compliance") or {}).get("vertical") or ir.get("businessCategory") or ""
    identity = ir.get("identity") or {}
    collects = {
        "name": True,
        "email": True,
        "phone": "whatsapp" in features or "booking" in features,
        "location": "maps" in features,
        "paymentInfo": "payments" in features,
        "healthInfo": str(vertical).lower() in ("healthcare", "clinic"),
    }
    return {
        "schemaVersion": "2026-09-13",
        "platform": "google_play",
        "appName": ir.get("appName") or ir.get("businessName") or "Zappora App",
        "packageName": identity.get("androidPackageName", ""),
        "dataCollected": collects,
        "dataSharedWithThirdParties": {
            "paymentProcessor": "payments" in features,
            "cloudHosting": True,
            "analytics": "analytics" in features,
        },
        "securityPractices": {
            "dataEncryptedInTransit": True,
            "dataEncryptedAtRest": True,
            "usersCanRequestDeletion": True,
            "deletionEndpoint": "/account/delete",
        },
        "privacyPolicyUrl": identity.get("privacyPolicyUrl", ""),
        "accountDeletionSupported": True,
        "storeApprovalGuaranteed": False,
        "reviewNotes": (
            "App includes native booking, auth, and domain-specific dashboards. "
            "Not a thin WebView wrapper. Legal pages hosted on CloudFront. "
            "Store approval is determined by Google — Zappora provides readiness artifacts only."
        ),
    }


def generate_apple_app_privacy(ir: Dict[str, Any]) -> Dict[str, Any]:
    """App Store Connect App Privacy questionnaire helper."""
    features = _features(ir)
    vertical = (ir.get("compliance") or {}).get("vertical") or ir.get("businessCategory") or ""
    identity = ir.get("identity") or {}
    data_types: List[Dict[str, Any]] = [
        {"type": "Contact Info", "fields": ["Name", "Email Address"], "linkedToUser": True, "usedForTracking": False},
    ]
    if "maps" in features:
        data_types.append({"type": "Location", "fields": ["Coarse Location"], "linkedToUser": True, "usedForTracking": False})
    if "payments" in features:
        data_types.append({"type": "Financial Info", "fields": ["Payment Info"], "linkedToUser": True, "usedForTracking": False})
    if str(vertical).lower() in ("healthcare", "clinic"):
        data_types.append({"type": "Health & Fitness", "fields": ["Health"], "linkedToUser": True, "usedForTracking": False})
    return {
        "schemaVersion": "2026-09-13",
        "platform": "apple_app_store",
        "bundleId": identity.get("iosBundleId", ""),
        "privacyPolicyUrl": identity.get("privacyPolicyUrl", ""),
        "dataTypes": data_types,
        "tracking": False,
        "accountDeletionSupported": True,
        "storeApprovalGuaranteed": False,
        "reviewNotes": (
            "Native-integrated features include auth, booking, and vertical dashboards. "
            "Apple review outcome is not guaranteed. Follow GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md "
            "and App Store Review Guidelines 4.2/4.3 mitigation steps."
        ),
    }


def generate_store_manifests(ir: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "googlePlayDataSafety": generate_play_data_safety(ir),
        "appleAppPrivacy": generate_apple_app_privacy(ir),
    }
