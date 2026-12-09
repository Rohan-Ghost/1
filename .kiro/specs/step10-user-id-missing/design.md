# Bugfix Design: Step 10 "Missing the key user_id in the item"

## Overview

Step 10 of the deploy wizard fails because `save_onboarding` writes the wrong key to `zappora-onboarding`. The fix writes the table's real partition key and makes the bookkeeping write non-fatal, so a paid deployment is never blocked by it. No table, IAM, or infrastructure change is needed.

## Glossary

- **Onboarding table**: `zappora-onboarding`, live KeySchema `user_id` (HASH), no sort key.
- **Verified sub**: the `sub` claim of a Cognito token accepted by `api/create_order.py::_validate_token` (JWKS signature, issuer, audience, expiry).
- **Step 10 flow**: `beginDeploymentAfterPayment()` → `POST /onboarding` → `POST /deploy`.

## Bug Details

| Evidence | Source |
|----------|--------|
| `zappora-onboarding` KeySchema is `user_id` HASH | `DescribeTable`, account 343665659284, 2026-12-06 |
| `save_onboarding` writes `{"workspace_id", "payload", "result", ...}` with no `user_id` | `services/onboarding_service.py` |
| Platform Lambda env `ONBOARDING_TABLE=zappora-onboarding` | `GetFunctionConfiguration zappora-platform-api` |
| Step 10 calls `saveOnboarding` before `createDeployment`; the error aborts both | `frontend/deploy/components/onboarding.js` lines 1843-1849 |
| The other writes in the flow match their tables: payments `pk`/`sk`, deployments `deployment_id`, tenants `tenant_id` | `DescribeTable` vs `payment_store.py`, `deployments_service.py`, `repository.py` |

## Expected Behavior

See bugfix.md 2.1-2.3. The response body of `POST /onboarding` is unchanged (3.1).

## Hypothesized Root Cause

Confirmed, not hypothesized. The onboarding table was created with `user_id` as its key, while the code was written for a `workspace_id`-keyed table (as `scripts/configure-production-386441242657.ps1` defines it for another account). Every `PutItem` therefore fails validation. Because `_handle_onboarding` does not catch `ClientError`, the router returns the raw AWS message and the wizard stops before `POST /deploy`.

## Fix Implementation

### Key decisions

- **Match the live schema instead of recreating the table.** Recreating `zappora-onboarding` would be destructive and needs a migration. Writing `user_id` fixes the problem with code only.
- **Use only a verified identity as the key.** `sub` comes from `_validate_token`, the same validator `services/platform_admin.py` already reuses. A forged or expired token falls back to `workspace#<workspaceId>`, so a caller cannot write under another user's key.
- **Make the write non-fatal.** The onboarding row is bookkeeping. A DynamoDB failure is logged with its error code only and never stops the paid deployment.

### Changes by file

- `zappora-backend/services/onboarding_service.py`
  - New `onboarding_key(workspace_id, user_id) -> str`.
  - `save_onboarding(..., user_id=None) -> bool` writes `user_id` and `workspace_id`, catches `ClientError`, logs `ONBOARDING_SAVE_FAILED` with the error code, and returns `False`.
- `zappora-backend/handlers/routes_deploy.py`
  - New `_verified_user_id(event) -> str`, which returns the verified `sub` or `""`.
  - `_handle_onboarding` passes `user_id=_verified_user_id(event)`.

```mermaid
flowchart LR
  W[Step 10: POST /onboarding] --> V{_verified_user_id}
  V -->|valid token| S[user_id = sub]
  V -->|none or invalid| F["user_id = workspace#id"]
  S --> P[PutItem zappora-onboarding]
  F --> P
  P -->|ClientError| L[log error code, continue]
  P --> R[200 workspace]
  L --> R
  R --> D[POST /deploy → SF2]
```

### Error handling

`ClientError` from `PutItem` is caught and logged with its error code. The AWS message is never returned to the caller.

### Cost

No new resources. One `PutItem` per onboarding submission, which is what the code already attempts. Cost change is about $0.

## Correctness Properties

Generated-input testing adds little for a fixed key mapping, so deterministic example tests check each property.

### Property 1: Every onboarding item carries the partition key

For every call to `save_onboarding` with a workspace id, the item passed to `PutItem` contains a non-empty `user_id`: the verified `sub` when present, otherwise `workspace#<workspaceId>`.

**Validates: Requirements 2.1, 2.2**

### Property 2: Onboarding persistence never blocks deployment

For every `ClientError` raised by the onboarding `PutItem`, `POST /onboarding` returns 200 with the workspace, and the response contains no AWS error text.

**Validates: Requirements 2.3, 3.1**

## Testing Strategy

- **Exploration:** `tests/test_onboarding_service.py::test_item_includes_user_id_partition_key` fails on the unfixed code, because the item has no `user_id`.
- **Fix checks:** verified sub becomes the key; an invalid token falls back to the workspace key; `PutItem` failure still returns 200.
- **Preservation:** no table configured is a no-op; the response body is unchanged; existing payment, create-order, and queue-consumer tests (23) still pass.
- **Smoke (after deploy):** complete a test-mode checkout, confirm Step 10 shows no error, an item appears in `zappora-onboarding` with `user_id` = your Cognito sub, and a `pay-<id>` SF2 execution starts.
