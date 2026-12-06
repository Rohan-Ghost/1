"""
Production AWS resource names — us-east-1.

Values are read from environment variables first, then fall back to
config/aws-production.json. No resources are created here.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict


@lru_cache(maxsize=1)
def load_production_config() -> Dict[str, Any]:
    config_path = Path(__file__).resolve().parents[2] / "config" / "aws-production.json"
    if config_path.exists():
        with config_path.open(encoding="utf-8-sig") as handle:
            return json.load(handle)
    return {}


def region() -> str:
    return os.environ.get("AWS_REGION") or os.environ.get("COGNITO_REGION") or load_production_config().get("region", "us-east-1")


def account_id() -> str:
    return os.environ.get("AWS_ACCOUNT_ID", "")


def production_pipeline_version() -> str:
    return os.environ.get("SF2_PIPELINE_VERSION", "v2").lower()


def _normalize_production_kind(kind: str) -> str:
    """Route generic 'production' to v1 or v2 based on SF2_PIPELINE_VERSION."""
    if kind != "production":
        return kind
    return "production_v1" if production_pipeline_version() == "v1" else "production_v2"


def production_state_machine_arn() -> str:
    """Canonical SF2 production state machine ARN (v2 by default)."""
    return state_machine_arn(_normalize_production_kind("production"))


def state_machine_name(kind: str) -> str:
    kind = _normalize_production_kind(kind)
    cfg = load_production_config().get("stepFunctions", {})

    env_key = {
        "preview": "PREVIEW_STATE_MACHINE_NAME",
        "production_v2": "PRODUCTION_STATE_MACHINE_NAME_V2",
        "production_v1": "PRODUCTION_STATE_MACHINE_NAME_V1",
    }.get(kind, "")
    if env_key and os.environ.get(env_key):
        return os.environ[env_key]

    if kind == "preview":
        return cfg.get("previewPipeline", "sf1-zappora-preview-pipeline-final")
    if kind == "production_v2":
        return cfg.get("productionDeploymentV2", "sf2-production-deployment-v2")
    if kind == "production_v1":
        return cfg.get("productionDeployment", "sf2-production-deployment")
    return cfg.get("productionDeploymentV2", "sf2-production-deployment-v2")


def state_machine_arn(kind: str) -> str:
    kind = _normalize_production_kind(kind)
    cfg = load_production_config().get("stepFunctions", {})

    if kind == "preview":
        if os.environ.get("PREVIEW_STATE_MACHINE_ARN"):
            return os.environ["PREVIEW_STATE_MACHINE_ARN"]

    if kind == "production_v2":
        # v2 must never fall through to legacy PRODUCTION_STATE_MACHINE_ARN (v1).
        for key in ("SF2_STATE_MACHINE_ARN_V2", "PRODUCTION_STATE_MACHINE_ARN_V2"):
            if os.environ.get(key):
                return os.environ[key]
        if cfg.get("productionDeploymentV2Arn"):
            return cfg["productionDeploymentV2Arn"]
        return f"arn:aws:states:{region()}:343665659284:stateMachine:sf2-production-deployment-v2"

    if kind == "production_v1":
        for key in ("SF2_STATE_MACHINE_ARN_V1", "PRODUCTION_STATE_MACHINE_ARN"):
            if os.environ.get(key):
                return os.environ[key]
        if cfg.get("productionDeploymentArn"):
            return cfg["productionDeploymentArn"]
        return f"arn:aws:states:{region()}:343665659284:stateMachine:sf2-production-deployment"

    acct = account_id() or "343665659284"
    name = state_machine_name(kind)
    return f"arn:aws:states:{region()}:{acct}:stateMachine:{name}"


def state_machine_account_id(kind: str = "production") -> str:
    arn = state_machine_arn(kind)
    parts = arn.split(":")
    if len(parts) > 4:
        return parts[4]
    sts = __import__("boto3").client("sts")
    return sts.get_caller_identity()["Account"]


def table_name(key: str) -> str:
    env_map = {
        "plans": "PLANS_TABLE",
        "payments": "PAYMENTS_TABLE",
        "deployments": "DEPLOYMENTS_TABLE",
        "onboarding": "ONBOARDING_TABLE",
        "early_access": "TABLE_NAME",
        "projects": "PROJECTS_TABLE_NAME",
    }
    env_key = env_map.get(key, "")
    if env_key and os.environ.get(env_key):
        return os.environ[env_key]

    defaults = load_production_config().get("dynamodb", {})
    fallback = {
        "plans": defaults.get("plansTable", "Plans"),
        "payments": defaults.get("paymentsTable", "zappora-payments"),
        "projects": defaults.get("projectsTable", "zappora-projects"),
    }
    return fallback.get(key, "")


def amplify_app_id() -> str:
    return os.environ.get("AMPLIFY_APP_ID") or load_production_config().get("amplify", {}).get("appId", "")


def route53_hosted_zone_id() -> str:
    return os.environ.get("ROUTE53_HOSTED_ZONE_ID") or load_production_config().get("route53", {}).get("hostedZoneId", "")


def cloudfront_distribution_ids() -> list[str]:
    raw = os.environ.get("CLOUDFRONT_DISTRIBUTION_IDS", "")
    if raw:
        return [item.strip() for item in raw.split(",") if item.strip()]
    return list(load_production_config().get("cloudFront", {}).get("distributionIds", []))

