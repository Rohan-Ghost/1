"""SF2 provider preflight: fail at Planning when an entitled provider cannot work.

ProductionQA runs the same provider checks, but only after Bedrock generation and an
Amplify deploy (about 8 minutes and real cost). This preflight applies the same rules
before any of that work, using only configuration and a read-only SES identity check.
"""

from __future__ import annotations

import logging
from typing import Iterable, List, TypedDict

from sf2.feature_quality_gate import _strict_mode
from tenant_runtime.integrations import email_service, whatsapp_service
from tenant_runtime.plan_gate import tenant_allowed_modules

logger = logging.getLogger(__name__)

_WHATSAPP_MSG = "WhatsApp feature enabled but WHATSAPP_ACCESS_TOKEN / WHATSAPP_PHONE_NUMBER_ID not configured"


class PreflightResult(TypedDict):
    passed: bool
    issues: List[str]
    warnings: List[str]


class ProviderPreflightError(RuntimeError):
    """An entitled provider is not ready, so ProductionQA would block go-live."""


def _check_email(issues: List[str], warnings: List[str], strict: bool) -> None:
    status = email_service.sender_identity_status()
    if status == "verified":
        return
    if status == "unknown":
        warnings.append("Email: SES sender verification could not be checked; ProductionQA will test it")
        return
    if status == "unconfigured":
        msg = "Email feature enabled but SES_FROM_EMAIL is not configured"
    else:
        msg = (
            f"Email: SES sender {email_service.SES_FROM_EMAIL} and its domain are not verified in "
            f"{email_service.SES_REGION}; verify the SES domain identity before running SF2"
        )
    (issues if strict else warnings).append(msg)


def _check_whatsapp(issues: List[str], warnings: List[str], strict: bool) -> None:
    if whatsapp_service.is_configured():
        return
    from sf2.qa_orchestrator import whatsapp_gate_bypass_enabled

    if whatsapp_gate_bypass_enabled():
        warnings.append(f"[deferred bypass] {_WHATSAPP_MSG}")
        return
    (issues if strict else warnings).append(_WHATSAPP_MSG)


def check_provider_readiness(features: Iterable[str]) -> PreflightResult:
    """Apply ProductionQA's email and WhatsApp provider rules to the entitled features."""
    modules = tenant_allowed_modules({"features": list(features)})
    strict = _strict_mode()
    issues: List[str] = []
    warnings: List[str] = []
    if "email" in modules:
        _check_email(issues, warnings, strict)
    if "whatsapp" in modules:
        _check_whatsapp(issues, warnings, strict)
    return {"passed": not issues, "issues": issues, "warnings": warnings}


def enforce_provider_readiness(features: Iterable[str]) -> PreflightResult:
    """Raise ProviderPreflightError listing every blocking issue; otherwise return the result."""
    result = check_provider_readiness(features)
    for warning in result["warnings"]:
        logger.warning("SF2 provider preflight: %s", warning)
    if not result["passed"]:
        logger.error("SF2 provider preflight failed: %s", "; ".join(result["issues"]))
        raise ProviderPreflightError("Provider preflight failed: " + "; ".join(result["issues"]))
    return result
