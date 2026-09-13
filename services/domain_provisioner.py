"""Custom domain provisioning — Route53 + CloudFront alias (Scale white-label)."""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

HOSTED_ZONE_ID = os.environ.get("ROUTE53_HOSTED_ZONE_ID", "")
CLOUDFRONT_DOMAIN = os.environ.get(
    "PREVIEW_CLOUDFRONT_DOMAIN",
    "d1m9w6nt5ms7rk.cloudfront.net",
)
PLATFORM_DOMAIN = os.environ.get("ZAPPORA_PLATFORM_DOMAIN", "zappora.co")


def _route53():
    return boto3.client("route53")


def _normalize_domain(value: str) -> str:
    domain = (value or "").strip().lower()
    domain = re.sub(r"^https?://", "", domain)
    return domain.rstrip("/").split("/")[0]


def validate_custom_domain(domain: str) -> Dict[str, Any]:
    domain = _normalize_domain(domain)
    if not domain:
        return {"valid": False, "error": "Domain is required."}
    if not re.match(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$", domain):
        return {"valid": False, "error": "Invalid domain format."}
    if domain.endswith(".amazonaws.com") or domain.endswith(".cloudfront.net"):
        return {"valid": False, "error": "Cannot use AWS system domains."}
    return {"valid": True, "domain": domain}


def provision_custom_domain(
    *,
    tenant_id: str,
    custom_domain: str,
    project_id: str = "",
) -> Dict[str, Any]:
    """
    Provision DNS for custom domains on zappora.co hosted zone or return CNAME instructions.
    AWS Well-Architected: explicit DNS ownership, no silent failures.
    """
    check = validate_custom_domain(custom_domain)
    if not check.get("valid"):
        return {"status": "invalid", "error": check.get("error", "Invalid domain")}

    domain = check["domain"]
    target = CLOUDFRONT_DOMAIN
    cname_target = target

    if domain.endswith(f".{PLATFORM_DOMAIN}") and HOSTED_ZONE_ID:
        record_name = domain if domain.endswith(".") else f"{domain}."
        try:
            _route53().change_resource_record_sets(
                HostedZoneId=HOSTED_ZONE_ID,
                ChangeBatch={
                    "Comment": f"Zappora tenant {tenant_id} custom domain",
                    "Changes": [
                        {
                            "Action": "UPSERT",
                            "ResourceRecordSet": {
                                "Name": record_name,
                                "Type": "CNAME",
                                "TTL": 300,
                                "ResourceRecords": [{"Value": cname_target}],
                            },
                        }
                    ],
                },
            )
            return {
                "status": "provisioned",
                "domain": domain,
                "dnsType": "CNAME",
                "target": cname_target,
                "liveUrl": f"https://{domain}/live/{project_id}/index.html" if project_id else f"https://{domain}",
                "managed": True,
            }
        except ClientError as exc:
            logger.warning("Route53 UPSERT failed for %s: %s", domain, exc)
            return {
                "status": "manual",
                "domain": domain,
                "dnsType": "CNAME",
                "target": cname_target,
                "error": exc.response["Error"].get("Message", str(exc)),
            }

    return {
        "status": "manual",
        "domain": domain,
        "dnsType": "CNAME",
        "target": cname_target,
        "instructions": f"Add CNAME {domain} → {cname_target} at your DNS provider, then verify in dashboard.",
        "managed": False,
    }
