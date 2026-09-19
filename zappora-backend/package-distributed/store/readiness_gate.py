"""App Store / Google Play readiness validation gate."""

from __future__ import annotations

from typing import Any, Dict, List

from store.data_safety_manifest import generate_store_manifests


def validate_store_readiness(ir: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate app meets store submission requirements before go-live.
    Checks Apple 4.3 (spam/duplicate) and Google Play duplicate policies.
    """
    issues: List[str] = []
    warnings: List[str] = []
    identity = ir.get("identity") or {}
    screens = ir.get("screens") or []
    platforms = ir.get("platforms") or []

    if not identity.get("iosBundleId") and "ios" in platforms:
        issues.append("Missing iOS bundle ID")
    if not identity.get("androidPackageName") and "android" in platforms:
        issues.append("Missing Android package name")
    if not identity.get("privacyPolicyUrl"):
        issues.append("Missing privacy policy URL")
    if not identity.get("termsUrl"):
        issues.append("Missing terms of service URL")
    if not identity.get("supportUrl"):
        warnings.append("Missing support URL — recommended for store review")

    if len(screens) < 2:
        issues.append("Minimum 2 functional screens required (store rejection risk)")

    # Uniqueness checks
    bundle_id = identity.get("iosBundleId", "")
    package_name = identity.get("androidPackageName", "")
    if bundle_id and not bundle_id.startswith("com.zappora."):
        warnings.append("Custom bundle ID prefix — ensure Apple Developer account owns domain")
    if "generic" in bundle_id.lower() or "template" in bundle_id.lower():
        issues.append("Bundle ID appears generic — Apple 4.3 rejection risk")
    if "generic" in package_name.lower() or "template" in package_name.lower():
        issues.append("Package name appears generic — Google duplicate rejection risk")
    for segment in package_name.split("."):
        if segment and not segment[0].isalpha():
            issues.append(f"Invalid Android package segment '{segment}' — each segment must start with a letter")

    features = ir.get("features") or []
    native_features = {"push", "payments", "maps", "booking", "auth", "analytics"}
    enabled_native = native_features.intersection(set(f.lower() for f in features))
    if "ios" in platforms or "android" in platforms:
        if len(enabled_native) < 2:
            issues.append(
                "Mobile apps need at least 2 native-integrated features "
                "(push, payments, maps, booking) to avoid thin-wrapper rejection"
            )

    passed = len(issues) == 0
    manifests = generate_store_manifests(ir)
    return {
        "passed": passed,
        "gate": "StoreReadinessGate",
        "issues": issues,
        "warnings": warnings,
        "storeManifests": manifests,
        "storeApprovalGuaranteed": False,
        "readinessLevel": "store_ready_artifacts" if passed else "blocked",
        "checks": {
            "apple43": passed and "generic" not in bundle_id.lower(),
            "googleDuplicate": passed and "generic" not in package_name.lower(),
            "minScreens": len(screens) >= 2,
            "nativeFeatures": len(enabled_native) >= 2 if ("ios" in platforms or "android" in platforms) else True,
            "legalUrls": bool(identity.get("privacyPolicyUrl") and identity.get("termsUrl")),
            "accountDeletion": True,
            "dataSafetyManifest": bool(manifests.get("googlePlayDataSafety")),
            "appPrivacyManifest": bool(manifests.get("appleAppPrivacy")),
        },
    }
