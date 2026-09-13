"""Generate unique, store-safe app identity per tenant."""

from __future__ import annotations

import hashlib
import re
import uuid
from typing import Any, Dict


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:32] or "app"


def _android_package_segment(value: str) -> str:
    """Android package segments must start with a letter."""
    segment = re.sub(r"[^a-z0-9]", "", value.lower())
    if not segment or not segment[0].isalpha():
        segment = f"a{segment}"
    return segment[:20] or "app"


def generate_app_identity(
    project: Dict[str, Any],
    plan: Dict[str, Any],
    base_domain: str = "zappora.app",
    *,
    project_id: str = "",
    cloudfront_domain: str = "",
) -> Dict[str, Any]:
    """
    Generate unique bundle IDs, URLs, and signing profile for store-safe apps.
    """
    app_name = project.get("appName") or project.get("app_name") or "ZapporaApp"
    project_id = project_id or project.get("project_id") or project.get("projectId") or uuid.uuid4().hex[:12]
    user_id = project.get("user_id") or project.get("userId") or "user"
    tenant_slug = _slugify(app_name)
    short_id = hashlib.sha256(f"{user_id}:{project_id}".encode()).hexdigest()[:8]

    ios_bundle = f"com.zappora.{tenant_slug}.{short_id}"
    android_package = f"app.zappora.{_android_package_segment(tenant_slug)}.{_android_package_segment(short_id)}"
    web_subdomain = f"{tenant_slug}-{short_id}.{base_domain}"

    signing_profile = plan.get("signing", "shared_pool")
    icon_set_id = f"icon-{short_id}"
    splash_set_id = f"splash-{short_id}"

    cdn = cloudfront_domain or ""
    if cdn and project_id:
        base_url = f"https://{cdn}/live/{project_id}"
        privacy_url = f"{base_url}/legal/privacy.html"
        terms_url = f"{base_url}/legal/terms.html"
        refund_url = f"{base_url}/legal/refund.html"
        support_url = f"{base_url}/index.html#contact"
    else:
        base_url = f"https://{web_subdomain}"
        privacy_url = f"{base_url}/legal/privacy"
        terms_url = f"{base_url}/legal/terms"
        refund_url = f"{base_url}/legal/refund"
        support_url = f"{base_url}/support"
    return {
        "iosBundleId": ios_bundle,
        "androidPackageName": android_package,
        "webSubdomain": web_subdomain,
        "webUrl": base_url if cdn else base_url,
        "privacyPolicyUrl": privacy_url,
        "termsUrl": terms_url,
        "refundPolicyUrl": refund_url,
        "supportUrl": support_url,
        "iconSetId": icon_set_id,
        "splashSetId": splash_set_id,
        "signingProfile": signing_profile,
        "appSlug": tenant_slug,
        "shortId": short_id,
    }
