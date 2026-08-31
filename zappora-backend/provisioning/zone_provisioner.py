"""Zone A/B/C infrastructure provisioning with scale profiles."""

from __future__ import annotations

from typing import Any, Dict, Optional


SCALE_PROFILES = {
    "SP-100K": {
        "dynamodbBilling": "PAY_PER_REQUEST",
        "lambdaConcurrency": 50,
        "cloudFrontPriceClass": "PriceClass_100",
        "cellCapacity": 100_000,
    },
    "SP-1M": {
        "dynamodbBilling": "PAY_PER_REQUEST",
        "lambdaConcurrency": 200,
        "cloudFrontPriceClass": "PriceClass_200",
        "cellCapacity": 1_000_000,
    },
    "SP-10M": {
        "dynamodbBilling": "PROVISIONED",
        "lambdaConcurrency": 1000,
        "cloudFrontPriceClass": "PriceClass_All",
        "cellCapacity": 10_000_000,
        "dedicatedVpc": True,
    },
    "SP-100M": {
        "dynamodbBilling": "PROVISIONED",
        "lambdaConcurrency": 5000,
        "cloudFrontPriceClass": "PriceClass_All",
        "cellCapacity": 100_000_000,
        "dedicatedVpc": True,
        "dedicatedAccount": True,
    },
}

ZONE_PROVISIONING = {
    "A": {
        "isolation": "shared",
        "vpc": False,
        "dedicatedKms": False,
        "waf": "shared",
    },
    "B": {
        "isolation": "network_isolated",
        "vpc": True,
        "dedicatedKms": True,
        "waf": "per-tenant",
        "privateSubnets": True,
    },
    "C": {
        "isolation": "full_stack",
        "vpc": True,
        "dedicatedKms": True,
        "waf": "per-tenant",
        "privateSubnets": True,
        "dedicatedAccount": True,
        "dataResidency": True,
    },
}


def provision_infrastructure(
    ir: Dict[str, Any],
    zone: str,
    scale_profile: str,
    plan_architecture: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Provision infrastructure based on compliance zone, scale profile, and plan tier."""
    zone_config = ZONE_PROVISIONING.get(zone, ZONE_PROVISIONING["A"])
    scale_config = SCALE_PROFILES.get(scale_profile, SCALE_PROFILES["SP-100K"])
    identity = ir.get("identity") or {}
    plan_arch = plan_architecture or ir.get("planArchitecture") or {}

    infra = {
        "zone": zone,
        "scaleProfile": scale_profile,
        "isolation": plan_arch.get("isolation") or zone_config["isolation"],
        "planTier": plan_arch.get("tier"),
        "apiGateway": plan_arch.get("apiGateway", {}),
        "hosting": plan_arch.get("hosting", {}),
        "observability": plan_arch.get("observability", {}),
        "provisioning": {
            "vpcId": f"vpc-{identity.get('shortId', 'shared')}" if zone_config.get("vpc") else None,
            "securityGroupId": f"sg-{identity.get('shortId', 'shared')}" if zone_config.get("vpc") else None,
            "kmsKeyId": f"kms-{identity.get('shortId', 'shared')}" if zone_config.get("dedicatedKms") else "aws-managed",
            "wafAclId": f"waf-{identity.get('shortId', 'shared')}" if zone_config.get("waf") == "per-tenant" else "shared-waf",
            "dynamodbBilling": scale_config["dynamodbBilling"],
            "lambdaConcurrency": scale_config["lambdaConcurrency"],
            "cloudFrontPriceClass": scale_config["cloudFrontPriceClass"],
            "cellCapacity": scale_config["cellCapacity"],
            "dedicatedAccount": zone_config.get("dedicatedAccount", False),
            "dataResidency": zone_config.get("dataResidency", False),
        },
        "status": "provisioned",
    }
    return infra
