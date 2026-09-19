"""Trim SF2 Lambda responses to stay within Step Functions payload limits."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict

# Step Functions task output limit is 256 KiB; keep headroom for JSON overhead.
_MAX_PAYLOAD_BYTES = 240_000
_STRING_OMIT_THRESHOLD = 512
_OMIT_KEYS = frozenset(
    {
        "html",
        "production_html",
        "sanitizedHtml",
        "raw",
        "rawText",
        "kiroDesign",
        "design",
        "frontendBrief",
        "prompt",
        "excerpt",
        "app_tsx",
        "appTsx",
        "mobileSource",
        "generatedCode",
        "deploymentManifest",
    }
)
_OMIT_NESTED_KEYS = frozenset(
    {
        "agentSwarm",
        "agentReview",
        "agentDevOps",
        "kiro",
        "supervisor",
        "frontend",
        "backend",
        "security",
        "quality",
        "devops",
        "productionFrontend",
    }
)


def _omit_large_value(key: str, value: Any) -> Any:
    if key in _OMIT_KEYS:
        if isinstance(value, str):
            return f"[omitted {len(value)} chars]" if value else value
        if isinstance(value, dict):
            return {sub_key: _omit_large_value(sub_key, sub_val) for sub_key, sub_val in value.items()}
    if key in _OMIT_NESTED_KEYS and isinstance(value, dict):
        return _summarize_agent_blob(value)
    return value


def _summarize_agent_blob(blob: Dict[str, Any]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for key in ("passed", "approved", "score", "source", "blocked", "blockReason", "status", "deploymentReady"):
        if key in blob:
            summary[key] = blob[key]
    issues = blob.get("issues")
    if isinstance(issues, list):
        summary["issues"] = [
            issue if isinstance(issue, str) else {
                "severity": issue.get("severity"),
                "finding": issue.get("finding"),
            }
            for issue in issues[:5]
            if issue
        ]
    warnings = blob.get("warnings")
    if isinstance(warnings, list) and warnings:
        summary["warnings"] = warnings[:5]
    phases = blob.get("phases")
    if isinstance(phases, list):
        summary["phases"] = phases
    model = blob.get("model")
    if model:
        summary["model"] = model
    return summary


def _omit_large_strings(node: Any, parent_key: str = "") -> Any:
    if isinstance(node, dict):
        cleaned: Dict[str, Any] = {}
        for key, value in node.items():
            value = _omit_large_value(key, value)
            if (
                isinstance(value, str)
                and len(value) > _STRING_OMIT_THRESHOLD
                and not value.startswith(("http", "s3://"))
            ):
                cleaned[key] = f"[omitted {len(value)} chars]"
                continue
            cleaned[key] = _omit_large_strings(value, key)
        return cleaned
    if isinstance(node, list):
        return [_omit_large_strings(item, parent_key) for item in node]
    if (
        isinstance(node, str)
        and len(node) > _STRING_OMIT_THRESHOLD
        and not node.startswith(("http", "s3://"))
    ):
        return f"[omitted {len(node)} chars]"
    return node


def _summarize_ir(ir: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "projectId": ir.get("projectId"),
        "appName": ir.get("appName"),
        "vertical": ir.get("vertical"),
        "platforms": ir.get("platforms"),
        "identity": {
            "webUrl": (ir.get("identity") or {}).get("webUrl"),
            "androidPackageName": (ir.get("identity") or {}).get("androidPackageName"),
            "iosBundleId": (ir.get("identity") or {}).get("iosBundleId"),
        },
    }


def trim_pipeline_response(result: Dict[str, Any]) -> Dict[str, Any]:
    """Return a Step Functions-safe copy of the pipeline result."""
    if not isinstance(result, dict):
        return result

    trimmed = _omit_large_strings(deepcopy(result))
    ir = trimmed.get("ir")
    if isinstance(ir, dict):
        trimmed["ir"] = _summarize_ir(ir)

    payload = json.dumps(trimmed, default=str).encode("utf-8")
    if len(payload) <= _MAX_PAYLOAD_BYTES:
        return trimmed

    summary = {
        "success": trimmed.get("success"),
        "status": trimmed.get("status"),
        "error": trimmed.get("error"),
        "liveUrl": trimmed.get("liveUrl") or trimmed.get("websiteUrl"),
        "websiteUrl": trimmed.get("websiteUrl") or trimmed.get("liveUrl"),
        "apiUrl": trimmed.get("apiUrl"),
        "dashboardUrl": trimmed.get("dashboardUrl"),
        "tenantId": trimmed.get("tenantId"),
        "amplifyAppId": trimmed.get("amplifyAppId"),
        "deploymentManifestUrl": trimmed.get("deploymentManifestUrl"),
        "qualityGate": trimmed.get("qualityGate"),
        "storeGate": trimmed.get("storeGate"),
        "artifacts": trimmed.get("artifacts"),
        "bundleIds": trimmed.get("bundleIds"),
        "tenant": trimmed.get("tenant"),
        "trimmed": True,
        "trimReason": "payload_exceeded_step_functions_limit",
    }
    if isinstance(ir, dict):
        summary["ir"] = _summarize_ir(ir)
    stages = trimmed.get("stages")
    if isinstance(stages, list):
        summary["stages"] = [
            {"name": stage.get("name"), "status": stage.get("status")}
            for stage in stages
            if isinstance(stage, dict)
        ]
    return summary
