"""SF2 distributed QA gate validators — thin wrappers over existing QA logic."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Tuple

from compliance.domain_packs import assert_vertical_deployable
from services.html_completeness import validate_production_html
from sf2.plan_architecture import get_plan_architecture, normalize_plan_id
from sf2.qa_orchestrator import run_production_qa_cycle
from tenant_runtime.cognito_provisioner import cognito_users_ready, ensure_cognito_users_for_app
from sf2.quality_gate import validate_html_quality, validate_live_frontend_url, validate_tenant_api
from store.readiness_gate import validate_store_readiness


def _strict() -> bool:
    return os.environ.get("SF2_QUALITY_GATE_STRICT", "false").lower() in ("1", "true", "yes")


def _report(gate: str, passed: bool, issues: List[str], warnings: List[str]) -> Dict[str, Any]:
    return {
        "passed": passed,
        "gate": gate,
        "issues": issues,
        "warnings": warnings,
        "strict": _strict(),
    }


def run_qa_spec(state: Dict[str, Any]) -> Dict[str, Any]:
    """Validate planning outputs before IR compile."""
    issues: List[str] = []
    warnings: List[str] = []

    compliance = state.get("compliance") or {}
    segregation = state.get("segregation") or {}
    plan_architecture = state.get("plan_architecture") or {}
    supervisor_plan = state.get("supervisor_plan") or {}

    try:
        assert_vertical_deployable(compliance.get("vertical", "allowed"), compliance.get("zone", "A"))
    except Exception as exc:
        issues.append(str(getattr(exc, "message", exc)))

    platforms = segregation.get("platforms") or []
    if not platforms:
        issues.append("No platforms selected in deploy payload")

    features = plan_architecture.get("features") or []
    if not features:
        warnings.append("Plan has no entitled features")

    if not supervisor_plan and _strict():
        warnings.append("Supervisor plan missing — using defaults")

    plan_id = normalize_plan_id(plan_architecture.get("planId", "launch"))
    try:
        get_plan_architecture(plan_id)
    except Exception as exc:
        issues.append(f"Plan architecture invalid: {exc}")

    passed = len(issues) == 0
    return _report("spec", passed, issues, warnings)


def run_qa_backend(state: Dict[str, Any]) -> Dict[str, Any]:
    """API health, tenant seeds, auth smoke."""
    issues: List[str] = []
    warnings: List[str] = []

    backend = state.get("backend") or {}
    tenant_config = state.get("tenant_config") or backend.get("tenant") or {}
    api_url = backend.get("apiUrl", "")
    api_key = tenant_config.get("apiKey") or tenant_config.get("api_key") or ""

    api_issues, api_warnings = validate_tenant_api(api_url, api_key)
    issues.extend(api_issues)
    warnings.extend(api_warnings)

    if not tenant_config.get("tenantId"):
        issues.append("Tenant ID missing after BackendBuild")

    ir = state.get("ir") or {}
    project = state.get("project") or {}
    vertical = tenant_config.get("vertical") or ir.get("vertical", "default")
    app_name = ir.get("appName") or project.get("appName") or "App"
    tenant_id = tenant_config.get("tenantId") or backend.get("tenantId") or ""
    cognito = dict(tenant_config.get("cognitoUsers") or {})
    if tenant_id and not cognito_users_ready(cognito):
        cognito = ensure_cognito_users_for_app(tenant_id, vertical, app_name)
    cognito_errors = [str(e) for e in (cognito.get("errors") or []) if e]
    if cognito_errors:
        issues.append(f"Cognito provisioning failed during BackendBuild: {cognito_errors[0]}")
    elif not cognito_users_ready(cognito) and _strict():
        issues.append("Cognito provisioning produced zero users — check sf2-distributed-pipeline-role IAM")

    modules = tenant_config.get("modules") or backend.get("modules") or {}
    if not modules and _strict():
        warnings.append("No tenant modules provisioned")

    passed = len(issues) == 0
    return _report("backend", passed, issues, warnings)


def run_qa_frontend(state: Dict[str, Any]) -> Dict[str, Any]:
    """HTML completeness, runtime hooks, agent review gate."""
    issues: List[str] = []
    warnings: List[str] = []

    production_html = state.get("production_html", "")
    agent_review = state.get("agent_review") or {}

    if agent_review.get("blocked"):
        issues.append(agent_review.get("blockReason", "Security agent blocked deployment"))

    html_issues, html_warnings = validate_html_quality(production_html)
    issues.extend(html_issues)
    warnings.extend(html_warnings)

    mnc_issues, mnc_warnings = validate_production_html(production_html)
    if _strict():
        issues.extend(mnc_issues)
    else:
        warnings.extend(mnc_issues)
    warnings.extend(mnc_warnings)

    plan_architecture = state.get("plan_architecture") or {}
    client_stack = plan_architecture.get("clientStack") or {}
    if int(client_stack.get("architectureVersion", 2)) >= 2:
        warnings.append("Architecture 2: Next.js static export is primary web surface; HTML is QA/fallback")

    passed = len(issues) == 0
    return _report("frontend", passed, issues, warnings)


def run_qa_production(state: Dict[str, Any]) -> Dict[str, Any]:
    """Full production QA cycle + store readiness."""
    project = state["project"]
    ir = state["ir"]
    backend = state["backend"]
    plan = state["plan"]
    plan_architecture = state["plan_architecture"]
    tenant_config = state.get("tenant_config") or backend.get("tenant") or {}
    production_html = state.get("production_html", "")
    mobile_artifacts = state.get("mobile_artifacts") or {}

    web_deploy = state.get("web_deploy") or {}
    live_url = state.get("live_url") or web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or ""
    live_issues, live_warnings = validate_live_frontend_url(live_url)

    quality_gate = run_production_qa_cycle(
        project=project,
        plan=plan,
        supervisor_plan=state.get("supervisor_plan") or {},
        html=production_html,
        api_url=backend.get("apiUrl", ""),
        api_key=tenant_config.get("apiKey") or tenant_config.get("api_key") or "",
        artifacts=mobile_artifacts,
        ir=ir,
        tenant_config=tenant_config,
        backend_data=backend,
        plan_architecture=plan_architecture,
        live_url=live_url,
    )

    store_gate = validate_store_readiness(ir)
    issues = list(quality_gate.get("issues") or [])
    warnings = list(quality_gate.get("warnings") or [])
    if _strict():
        issues.extend(live_issues)
    else:
        warnings.extend(live_issues)
    warnings.extend(live_warnings)

    if not quality_gate.get("passed"):
        issues.append("Production QA cycle failed")
    if not store_gate.get("passed"):
        issues.extend(store_gate.get("issues") or ["Store readiness gate failed"])

    passed = quality_gate.get("passed") and store_gate.get("passed")
    report = _report("production", passed, issues, warnings)
    report["qualityGate"] = quality_gate
    report["storeGate"] = store_gate
    return report
