"""SF2 production quality gate — web, API, and mobile artifact validation."""

from __future__ import annotations

import os
import re
import zipfile
from io import BytesIO
from typing import Any, Dict, List, Tuple

import boto3
from botocore.exceptions import ClientError


def _strict_mode() -> bool:
    return os.environ.get("SF2_QUALITY_GATE_STRICT", "false").lower() in ("1", "true", "yes")


def is_valid_apk_bytes(data: bytes) -> bool:
    """True if bytes look like a real Android APK (ZIP with AndroidManifest)."""
    if not data or len(data) < 22:
        return False
    if data[:2] != b"PK":
        return False
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as archive:
            names = archive.namelist()
            if "AndroidManifest.xml" not in names:
                return False
            if not any(n.endswith(".dex") for n in names):
                return False
            return True
    except zipfile.BadZipFile:
        return False


def validate_html_quality(html: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    if not html or len(html) < 500:
        issues.append("HTML is empty or too short for production")
        return issues, warnings

    lower = html.lower()
    if "<!doctype" not in lower:
        warnings.append("Missing DOCTYPE declaration")
    if "<html" not in lower:
        issues.append("Missing <html> root element")
    if 'name="viewport"' not in lower and "name='viewport'" not in lower:
        warnings.append("Missing viewport meta tag for mobile")
    if "lorem ipsum" in lower:
        issues.append("Placeholder lorem ipsum text detected")
    if re.search(r"\{\{[^}]+\}\}", html):
        issues.append("Unresolved template placeholders detected ({{...}})")
    if "<section" not in lower and "<main" not in lower:
        warnings.append("No semantic section/main landmarks")
    if "data-zp-action" not in html:
        warnings.append("Missing Zappora runtime action hooks (data-zp-action)")
    if "production-site-bridge" not in html and "production-runtime-loader" not in html and "zappora-production-runtime" not in html:
        warnings.append("Production runtime stack not injected")
    return issues, warnings


def validate_tenant_api(api_url: str, api_key: str = "") -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    if not api_url or not api_url.startswith("http"):
        issues.append("Tenant API URL is missing or invalid")
        return issues, warnings

    try:
        import urllib.request

        health_url = api_url.rstrip("/") + "/health"
        req = urllib.request.Request(health_url, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status != 200:
                issues.append(f"Tenant health check returned HTTP {resp.status}")
    except Exception as exc:
        issues.append(f"Tenant API health check failed: {exc}")

    if api_key:
        try:
            import urllib.request

            services_url = api_url.rstrip("/") + "/services"
            req = urllib.request.Request(services_url, method="GET")
            with urllib.request.urlopen(req, timeout=8) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                if resp.status != 200:
                    issues.append(f"Services endpoint returned HTTP {resp.status}")
                elif '"services"' not in body:
                    warnings.append("Services response missing services array")
        except Exception as exc:
            warnings.append(f"Services endpoint check: {exc}")

    return issues, warnings


def validate_mobile_artifacts(artifacts: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    apk_url = artifacts.get("androidApkUrl") or ""
    expo_url = artifacts.get("expoSourceZipUrl") or ""

    if not apk_url and not expo_url:
        warnings.append("No mobile artifacts produced")
        return issues, warnings

    if apk_url.startswith("s3://"):
        valid, detail = _check_s3_apk(apk_url)
        if not valid:
            issues.append(detail)
    elif apk_url.startswith("http"):
        warnings.append("APK URL is external — skipping binary validation")

    if expo_url.startswith("s3://") and not apk_url:
        warnings.append("Only Expo source zip available — APK not yet built")

    return issues, warnings


def _check_s3_apk(s3_uri: str) -> Tuple[bool, str]:
    parsed = s3_uri.replace("s3://", "").split("/", 1)
    if len(parsed) != 2:
        return False, "Invalid APK S3 URI"
    bucket, key = parsed
    try:
        obj = boto3.client("s3").get_object(Bucket=bucket, Key=key)
        data = obj["Body"].read()
        if is_valid_apk_bytes(data):
            return True, ""
        if data[:2] == b"PK" and b"README" in data[:2000]:
            return False, "APK artifact is a placeholder ZIP — not installable on Android"
        return False, "APK artifact is not a valid Android package (missing AndroidManifest.xml or classes.dex)"
    except ClientError as exc:
        return False, f"Could not read APK from S3: {exc}"


def run_quality_gate(
    *,
    html: str,
    api_url: str,
    api_key: str,
    artifacts: Dict[str, Any],
    ir: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Production quality gate — blocks go-live when critical checks fail.
    """
    issues: List[str] = []
    warnings: List[str] = []

    html_issues, html_warnings = validate_html_quality(html)
    template_issues = [i for i in html_issues if "template" in i.lower()]
    other_html_issues = [i for i in html_issues if i not in template_issues]
    issues.extend(template_issues)
    if _strict_mode():
        issues.extend(other_html_issues)
    else:
        warnings.extend(other_html_issues)
    warnings.extend(html_warnings)

    api_issues, api_warnings = validate_tenant_api(api_url, api_key)
    if _strict_mode():
        issues.extend(api_issues)
    else:
        warnings.extend(api_issues)
    warnings.extend(api_warnings)

    mobile_issues, mobile_warnings = validate_mobile_artifacts(artifacts)
    issues.extend(mobile_issues)
    warnings.extend(mobile_warnings)

    platforms = ir.get("platforms") or []
    if "android" in platforms and not artifacts.get("androidApkUrl") and not artifacts.get("expoSourceZipUrl"):
        warnings.append("Android platform selected but no mobile artifacts")

    passed = len(issues) == 0
    return {
        "passed": passed,
        "gate": "ProductionQualityGate",
        "issues": issues,
        "warnings": warnings,
        "checks": {
            "htmlValid": len(html_issues) == 0,
            "apiHealthy": len(api_issues) == 0,
            "mobileArtifacts": len(mobile_issues) == 0,
        },
    }
