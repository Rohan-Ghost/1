"""Unified IR builder and UI compiler."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

SCHEMA_ROOT = Path(__file__).resolve().parents[1] / "schema"


def _load_design_tokens(ui_tier: str) -> Dict[str, Any]:
    token_file = SCHEMA_ROOT / "design-tokens" / f"{ui_tier}.json"
    if token_file.exists():
        with token_file.open(encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads((SCHEMA_ROOT / "design-tokens" / "basic.json").read_text(encoding="utf-8"))


def _default_screens(features: List[str], vertical: str) -> List[str]:
    screens = ["home", "services"]
    feature_lower = {f.lower() for f in features}
    if "booking" in feature_lower:
        screens.append("booking")
    if "payments" in feature_lower:
        screens.append("checkout")
    if "crm" in feature_lower:
        screens.append("contacts")
    if "auth" in feature_lower:
        screens.append("login")
    if len(screens) < 3:
        screens.append("contact")
    return screens[:6]


def finalize_production_ir(
    project: Dict[str, Any],
    plan: Dict[str, Any],
    compliance: Dict[str, Any],
    identity: Dict[str, Any],
) -> Dict[str, Any]:
    """Build unified Production IR v1 from project config and plan entitlements."""
    features = project.get("features") or plan.get("features") or []
    platforms = project.get("platforms") or plan.get("platforms") or ["web"]
    ui_tier = plan.get("uiTier", "basic")
    design_tokens = _load_design_tokens(ui_tier)
    vertical = compliance.get("vertical", "allowed")

    return {
        "irVersion": "1.0",
        "projectId": project.get("project_id") or project.get("projectId"),
        "userId": project.get("user_id") or project.get("userId"),
        "planId": plan.get("planId"),
        "platforms": platforms,
        "features": features,
        "prompt": project.get("prompt", ""),
        "appName": project.get("appName") or project.get("app_name", ""),
        "domain": project.get("domain", {}),
        "vertical": vertical,
        "designTokens": design_tokens,
        "compliance": {
            "zone": compliance.get("zone", "A"),
            "packs": compliance.get("packs", []),
            "controls": compliance.get("controls", []),
        },
        "identity": identity,
        "scaleProfile": plan.get("scaleProfile", "SP-100K"),
        "screens": _default_screens(features, vertical),
        "backend": {},
        "infra": {},
        "artifacts": {},
    }


def compile_ui(ir: Dict[str, Any]) -> Dict[str, Any]:
    """Apply tiered UI compilation from design tokens."""
    tokens = ir.get("designTokens") or {}
    tier = tokens.get("tier", "basic")
    screens = ir.get("screens") or []

    compiled_screens = []
    for screen in screens:
        compiled_screens.append({
            "id": screen,
            "tier": tier,
            "layout": tokens.get("components", {}).get("navigation", "bottom-tabs"),
            "typography": tokens.get("typography", {}),
            "colors": tokens.get("colors", {}),
        })

    return {
        "uiTier": tier,
        "compiledScreens": compiled_screens,
        "theme": tokens,
        "screenCount": len(compiled_screens),
    }


def compile_web(ir: Dict[str, Any], ui_result: Dict[str, Any]) -> Dict[str, Any]:
    """Compile web deployment config from IR."""
    identity = ir.get("identity") or {}
    plan_arch = ir.get("planArchitecture") or {}
    client_stack = plan_arch.get("clientStack") or {}
    arch_version = int(client_stack.get("architectureVersion", 2))
    web_stack = client_stack.get("web") or {}

    if arch_version >= 2:
        framework = web_stack.get("framework", "nextjs")
        language = client_stack.get("language", "typescript")
    else:
        framework = "nextjs" if ir.get("designTokens", {}).get("tier") in ("premium", "bespoke") else "static"
        language = "javascript"

    return {
        "platform": "web",
        "url": identity.get("webUrl", ""),
        "framework": framework,
        "language": language,
        "output": web_stack.get("output", "export") if arch_version >= 2 else "static",
        "architectureVersion": arch_version,
        "screens": ui_result.get("compiledScreens", []),
        "status": "compiled",
    }


def compile_mobile(ir: Dict[str, Any], ui_result: Dict[str, Any], platform: str) -> Dict[str, Any]:
    """Compile mobile (React Native / Expo) build config from IR."""
    identity = ir.get("identity") or {}
    bundle_key = "iosBundleId" if platform == "ios" else "androidPackageName"
    plan_arch = ir.get("planArchitecture") or {}
    client_stack = plan_arch.get("clientStack") or {}
    mobile_stack = client_stack.get("mobile") or {}
    arch_version = int(client_stack.get("architectureVersion", 2))

    return {
        "platform": platform,
        "bundleId": identity.get(bundle_key, ""),
        "framework": mobile_stack.get("framework", "react-native") if arch_version >= 2 else "capacitor",
        "language": client_stack.get("language", "typescript") if arch_version >= 2 else "javascript",
        "expo": {
            "slug": identity.get("appSlug", "app"),
            "name": ir.get("appName", "App"),
            "scheme": identity.get("appSlug", "app"),
        },
        "screens": ui_result.get("compiledScreens", []),
        "signingProfile": identity.get("signingProfile", "shared_pool"),
        "buildTool": mobile_stack.get("buildTool", "expo-eas"),
        "architectureVersion": arch_version,
        "status": "compiled",
    }
