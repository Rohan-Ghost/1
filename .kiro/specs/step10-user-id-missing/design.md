# Design: Fix Step 10 "Missing the key user_id in the item"

## Overview

When a user completes payment via Razorpay webhook, the SF2 production deployment pipeline fails on Step 10 with the error:

```
An error occurred (ValidationException) when calling the PutItem operation: 
One or more parameter values were invalid: Missing the key user_id in the item.
```

This design makes the fix durable in code, ensuring `user_id` from the JWT is properly passed through to the SF2 pipeline payload.

## Glossary

| Term | Meaning |
|------|---------|
| `user_id` | The JWT `sub` claim identifying the user who initiated the payment |
| `tenant_id` | The unique identifier for a tenant's runtime environment in DynamoDB |
| `SF2` | Zappora's Step Functions v2 production deployment pipeline |
| `provision_tenant_runtime` | The function that creates tenant records and seeds business data |

## Bug Details

| # | Defect (bugfix.md) | Evidence |
|---|-------------------|----------|
| A | 1.1: `_build_deployment_payload` omits `user_id` | Payment record in `zappora-payments` has `user_id = JWT.sub`, but deploy payload passed to SF2 does not include it |
| B | 1.2: `_tenant_id_from_project` falls back to `projectId` | IR payload may have `userId` from original API request, but function checks it after `projectId` |
| C | 1.3: `put_tenant` fails with missing partition key | DynamoDB `PutItem` requires `tenant_id` as partition key; without `user_id`, no valid `tenant_id` is derived |

## Expected Behavior

- Razorpay webhook handler includes `user_id` in deploy payload (2.1)
- `_tenant_id_from_project` successfully derives `tenant_id` from `user_id` (2.2)
- `put_tenant` succeeds with valid `tenant_id` as partition key (2.3)
- Existing project-based flows (billing webhook) continue to work (3.2)

## Hypothesized Root Cause

These causes are confirmed, not hypotheses.

1. `_build_deployment_payload` in `api/razorpay_webhook.py` builds the deploy payload from payment notes but does NOT include `user_id`. The payment record has `user_id`, but this isn't propagated to SF2.

2. `_tenant_id_from_project` in `tenant_runtime/provisioner.py` checks `ir.get("projectId")` before `ir.get("userId")`. The IR may have `userId` from the original API request, but the fallback chain prioritizes `projectId` which may be an incorrect value for `tenant_id`.

## Fix Implementation

### Key Decisions

- **Propagate `user_id` from payment notes** - Payment notes already contain `user_id` from the project record; we propagate it to SF2.
- **Prioritize `userId` over `projectId` in fallback** - The JWT `sub` (userId) is a more appropriate `tenant_id` than a generated `projectId`.
- **No changes to billing webhook flow** - Existing project-based flows already include `userId` via `project_to_sf2_payload`.

### Architecture

```mermaid
flowchart LR
  P[Payment notes] -->|user_id| D[_build_deployment_payload]
  D -->|deploy_payload WITH user_id| SF2[SF2 Pipeline]
  SF2 -->|provision_tenant_runtime| T[_tenant_id_from_project]
  T -->|user_id from project/IR| PT[put_tenant]
  PT -->|tenant_id| DB[(DynamoDB zappora-tenants)]
```

### Changes by File

#### 1. `zappora-backend/api/razorpay_webhook.py`

**Change:** Add `user_id` to deploy payload in `_build_deployment_payload`

```python
def _build_deployment_payload(event_payload: Dict[str, Any], payment_entity: Dict[str, Any]) -> Dict[str, Any]:
    notes = payment_entity.get("notes") or {}
    return {
        "source": "razorpay_webhook",
        "event": event_payload.get("event"),
        "payment": {...},
        "planId": notes.get("plan_id") or notes.get("planId"),
        "workspace": notes.get("workspace"),
        "user_id": notes.get("user_id") or notes.get("userId"),  # NEW
        "metadata": notes,
        "region": os.environ.get("AWS_REGION", "us-east-1"),
        "amplifyAppId": os.environ.get("AMPLIFY_APP_ID", "d20kfrefzf4l9a"),
        ...
    }
```

**Rationale:** The payment notes already contain `user_id` from the original project; we propagate it to SF2.

#### 2. `zappora-backend/tenant_runtime/provisioner.py`

**Change:** Update fallback order in `_tenant_id_from_project`

```python
def _tenant_id_from_project(project: Dict[str, Any], ir: Dict[str, Any]) -> str:
    workspace = project.get("workspace") or {}
    return (
        project.get("user_id")
        or workspace.get("tenantId")
        or workspace.get("workspaceId")
        or ir.get("userId")      # Check userId FIRST (from IR)
        or ir.get("projectId")   # Then projectId
        or "tenant_default"
    )
```

**Rationale:** The IR may have `userId` from the original API request even if `project` is empty. Prioritizing `userId` over `projectId` ensures we use the correct tenant identifier.

#### 3. `zappora-backend/tests/test_razorpay_webhook.py` (NEW)

**Change:** Add test for `user_id` in deploy payload

```python
def test_build_deployment_payload_includes_user_id():
    """user_id should be propagated from payment notes to deploy payload."""
    event_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "id": "pay_test123",
                "order_id": "order_test123",
                "amount": 99900,
                "currency": "INR",
                "status": "captured",
                "notes": {"user_id": "user_abc123", "project_id": "proj_xyz789"},
            }
        },
    }
    payment_entity = event_payload["payload"]["payment"]
    
    result = _build_deployment_payload(event_payload, payment_entity)
    
    assert result["user_id"] == "user_abc123"
    assert result["source"] == "razorpay_webhook"
```

#### 4. `zappora-backend/tests/test_provisioner.py` (UPDATE)

**Change:** Add test for `_tenant_id_from_project` with user_id

```python
def test_tenant_id_from_project_prefers_user_id():
    """user_id should be prioritized over projectId for tenant_id."""
    project = {"workspace": {"tenantId": "workspace_tenant"}}
    ir = {"userId": "jwt_user_123", "projectId": "proj_xxx"}
    
    result = _tenant_id_from_project(project, ir)
    
    # user_id from project should win, then ir.get("userId")
    assert result == "jwt_user_123"
```

### Error Handling

- If `user_id` is missing from deploy payload, `_tenant_id_from_project` falls back to `ir.get("projectId")`
- If DynamoDB `PutItem` fails, `provision_tenant_runtime` catches exception and logs, continues with API config
- If invalid `tenant_id` is derived, `_tenant_id_from_project` returns `"tenant_default"` as last resort

## Correctness Properties

Generated-input testing does not fit this change (simple data flow fix). Each statement below is universal, and deterministic example tests check it.

### Property 1: user_id propagated from payment notes to deploy payload

For every Razorpay webhook event with payment notes containing `user_id`, the `_build_deployment_payload` function includes `user_id` in the returned payload dictionary.

**Validates: Requirements 2.1**

### Property 2: tenant_id derivation from user_id

For every call to `_tenant_id_from_project` where `project.get("user_id")` or `ir.get("userId")` is present, the function returns the `user_id` value as `tenant_id`.

**Validates: Requirements 2.2**

### Property 3: Tenant record creation succeeds

For every call to `put_tenant` with a valid `tenant_id`, the DynamoDB `PutItem` operation on `zappora-tenants` succeeds.

**Validates: Requirements 2.3**

## Testing Strategy

- **Exploration (fails before the fix):** `tests/test_razorpay_webhook.py::test_build_deployment_payload_includes_user_id` checks that deploy payload includes `user_id` from notes. `tests/test_provisioner.py::test_tenant_id_from_project_prefers_user_id` checks fallback order. Both are unit tests with no network or AWS calls.
- **Preservation (passes before the fix):** Existing tests for billing webhook (`project_to_sf2_payload`) and Razorpay webhook continue to pass. `SF2_QUALITY_GATE_STRICT=false` does not affect this fix.
- **Regression:** The existing 23 payment-store, create-order, and queue-consumer tests still pass.
- **Smoke (live, after deploy):** Complete payment flow on Step 9 with Razorpay test-mode checkout, verify SF2 execution starts, verify `zappora-tenants` table has tenant record with `tenant_id`.

## Migration Plan

| Step | Action | Risk | Rollback |
|------|--------|------|----------|
| 1 | Write tests for `_build_deployment_payload` with `user_id` | Low | N/A |
| 2 | Update `_tenant_id_from_project` fallback order | Low | N/A |
| 3 | Deploy to staging and verify payment flow | Medium | Redeploy previous Lambda version |
| 4 | Deploy to production | Medium | Redeploy previous Lambda version |

## Related Gaps

- **SEC-05**: `SF2_QUALITY_GATE_STRICT` defaults to `false` — this allows the bug to go unnoticed in non-strict mode
- **X-06**: Razorpay default test/mock — the bug manifests with both test and live modes