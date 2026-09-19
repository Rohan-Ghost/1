"""
DynamoDB deployment record schema — table: zappora-deployments

Primary key
  deployment_id     Step Functions execution name (pay-<suffix> or custom)

Partition design
  - One item per deployment; high cardinality from unique deployment_id
  - Avoid status-only GSIs (hot partition risk at scale)

Recommended GSI (Phase 2 — add when workspace listing is needed)
  by-workspace        workspace_id (HASH) + created_at (RANGE)

Fields
  workspace_id, tenant_id, organization_id — tenant context
  execution_arn, status, percent, stages
  payload             JSON string of deploy input
  artifacts           Build outputs (URLs, ARNs)
"""

from __future__ import annotations

from typing import Final

TABLE_NAME_DEFAULT: Final[str] = "zappora-deployments"

GSI_BY_WORKSPACE: Final[str] = "by-workspace"

STATUS_QUEUED: Final[str] = "queued"
STATUS_DEPLOYING: Final[str] = "deploying"
STATUS_LIVE: Final[str] = "live"
STATUS_FAILED: Final[str] = "failed"
