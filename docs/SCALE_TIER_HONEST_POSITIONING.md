# Scale Tier — Honest Positioning (Marketing Fork Decision)

**Decision (2026-09-13):** Option 2 — **Honest Shared Scale**

## What Scale delivers today

| Claim | Reality |
|-------|---------|
| Premium UI tier | ✅ `uiTier: premium` in plans |
| Higher API limits | ✅ Scale API GW throttle 20,000 req/s (shared) |
| Inventory, push, API keys, white-label | ✅ Backend + UI |
| Healthcare (Zone B controls) | ✅ Consent API, audit, Scale plan gate |
| Per-tenant network isolation | ❌ **Not implemented** — shared DynamoDB + platform Lambdas |
| Dedicated VPC/KMS/WAF per tenant | ❌ Metadata only in `zone_provisioner.py` |

## Approved marketing language

**Use:**
- "Scale plan — highest performance tier with inventory, push notifications, API access, and white-label branding"  
- "Healthcare apps require Scale for HIPAA-ready controls (consent, audit logging)"  
- "Shared multi-tenant AWS platform with plan-tier API isolation (separate API Gateway per plan)"  

**Do not use:**
- "Dedicated VPC per tenant" (unless Enterprise custom)  
- "Network isolated infrastructure" without Enterprise  
- "HIPAA compliant" — use **HIPAA-ready controls**  

## Enterprise path

Enterprise (`SP-100M`, Zone C) remains **sales-led** for dedicated account/VPC — not self-serve.

## Future (Option 1 backlog)

Real Scale isolation requires XL infra sprint: VPC module, per-tenant KMS, WAF, cell-based DynamoDB. Revisit when Enterprise revenue justifies cost.
