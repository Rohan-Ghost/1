# Requirements Document

## Introduction

When a user completes payment via Razorpay webhook, the SF2 production deployment pipeline fails on Step 10 with the error:

```
An error occurred (ValidationException) when calling the PutItem operation: One or more parameter values were invalid: Missing the key user_id in the item.
```

This occurs because the `user_id` from the JWT (stored in the payment record) is not being passed through to the SF2 pipeline payload, causing `provision_tenant_runtime` to fail when deriving the `tenant_id`.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a user completes payment via Razorpay webhook (`payment.captured`) THEN the deployment payload built by `_build_deployment_payload` does NOT include the `user_id` field, even though the payment record in `zappora-payments` has `user_id` set to the JWT `sub` claim.

1.2 WHEN the SF2 pipeline executes `sf2-stage-deploy-web` → `provision_tenant_runtime()` THEN `_tenant_id_from_project` fails to find `user_id` in the project object and falls back to `ir.get("userId")` or `ir.get("projectId")`, which may also be missing or incorrect.

1.3 WHEN `put_tenant()` is called without a valid `tenant_id` THEN the DynamoDB `PutItem` operation on `zappora-tenants` table fails because `tenant_id` is a required partition key.

### Expected Behavior (Correct)

2.1 WHEN a payment is captured via Razorpay webhook THEN the payment record in `zappora-payments` MUST include `user_id` (from JWT `sub`) and the deploy payload passed to SF2 MUST also include `user_id`.

2.2 WHEN SF2 pipeline calls `provision_tenant_runtime()` THEN `_tenant_id_from_project` MUST successfully derive the `tenant_id` from `project.get("user_id")` or `ir.get("userId")` and use it to create the tenant record.

2.3 WHEN `put_tenant()` is called THEN the DynamoDB `PutItem` operation MUST succeed with a valid `tenant_id` as the partition key.

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a project is created via SF1 preview THEN the project record in `zappora-projects` MUST still include `user_id` as before.

3.2 WHEN billing webhook is used (`source=billing_webhook`) THEN the deploy payload from `project_to_sf2_payload` MUST still include `userId`.

3.3 WHEN SF2 runs in local fallback mode (`SF2_PIPELINE_VERSION=v1`) THEN the `user_id` flow MUST remain unchanged.

## Requirements

### R1: user_id in Razorpay webhook deploy payload
**Validates: Bug Analysis 1.1**

The `_build_deployment_payload` function in `api/razorpay_webhook.py` MUST include `user_id` in the returned payload dictionary.

**Test:** Create a Razorpay webhook event with a payment that has `notes` containing `user_id` and verify `_build_deployment_payload` includes it in the output.

### R2: tenant_id derivation from user_id
**Validates: Bug Analysis 1.2**

The `_tenant_id_from_project` function in `tenant_runtime/provisioner.py` MUST successfully derive `tenant_id` from `user_id` in the project or IR.

**Test:** Call `_tenant_id_from_project` with a project containing `user_id` and verify the returned value matches.

### R3: Tenant record creation succeeds
**Validates: Bug Analysis 1.3**

The `put_tenant` function MUST successfully write to the `zappora-tenants` DynamoDB table when called with a valid `tenant_id`.

**Test:** Call `put_tenant` with a record containing `tenant_id` and verify the DynamoDB `PutItem` operation succeeds.

### R4: Payment record has user_id
**Validates: Payment Flow**

The `build_pending_payment_record` function in `services/payment_store.py` MUST include `user_id` set to the JWT `sub` claim.

**Test:** Call `build_pending_payment_record` with a valid `user_sub` and verify the returned record includes `user_id`.

### R5: No regression in project-based flows
**Validates: Regression Prevention 3.2**

The `project_to_sf2_payload` function in `services/dynamodb_service.py` MUST continue to include `userId` from the project record.

**Test:** Call `project_to_sf2_payload` with a project containing `user_id` and verify the output includes `userId`.

## Glossary

| Term | Meaning |
|------|---------|
| `user_id` | The JWT `sub` claim identifying the user who initiated the payment |
| `tenant_id` | The unique identifier for a tenant's runtime environment |
| `SF2` | Zappora's Step Functions v2 production deployment pipeline |
| `provision_tenant_runtime` | The function that creates tenant records and seeds business data |