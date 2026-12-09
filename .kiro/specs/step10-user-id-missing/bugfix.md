# Bugfix Requirements Document

## Introduction

On Step 10 of 11 (Deployment) of the deploy wizard, after a successful Razorpay payment, the user sees:

```
An error occurred (ValidationException) when calling the PutItem operation:
One or more parameter values were invalid: Missing the key user_id in the item.
```

Step 10 runs `beginDeploymentAfterPayment()` in `frontend/deploy/components/onboarding.js`, which calls `POST /onboarding` and then `POST /deploy`. The `/onboarding` call fails, so `/deploy` is never called and the paid customer gets no SF2 deployment.

The live table `zappora-onboarding` is keyed by `user_id` (HASH). `services/onboarding_service.py::save_onboarding` writes items keyed only by `workspace_id`, so DynamoDB rejects every write. The exception is not caught, and the raw AWS message reaches the browser.

An earlier version of this spec blamed the Razorpay webhook payload and `_tenant_id_from_project`. That was wrong: neither path writes a `user_id`-keyed table. The `user_id` added to the webhook payload in commit `c6406da` is harmless and stays.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN the wizard calls `POST /onboarding` on Step 10 THEN the system calls `PutItem` on `zappora-onboarding` with an item that has `workspace_id` but no `user_id`, and DynamoDB rejects it with `ValidationException`.

1.2 WHEN the onboarding `PutItem` fails THEN the system does not catch the error, returns the raw AWS error text to the browser, and the wizard never calls `POST /deploy`, so a paid customer gets no deployment.

### Expected Behavior (Correct)

2.1 WHEN the wizard calls `POST /onboarding` with a valid Cognito Bearer token THEN the system SHALL write the onboarding item with `user_id` set to the token's verified `sub`, and keep `workspace_id` as an attribute.

2.2 WHEN the request has no Bearer token or the token fails verification THEN the system SHALL write the item with `user_id = "workspace#<workspaceId>"`.

2.3 WHEN the onboarding `PutItem` fails for any DynamoDB reason THEN the system SHALL log the error code without the AWS message, still return 200 with the workspace, and let the wizard continue to `POST /deploy`.

### Unchanged Behavior (Regression Prevention)

3.1 WHEN `POST /onboarding` succeeds THEN the system SHALL CONTINUE TO return the same `workspace` and `organization` response body from `create_workspace`.

3.2 WHEN `ONBOARDING_TABLE` is not set THEN the system SHALL CONTINUE TO skip the write without error.

3.3 WHEN payments, deployments, or tenant records are written THEN the system SHALL CONTINUE TO use their existing keys (`pk`/`sk`, `deployment_id`, `tenant_id`).

3.4 WHEN a token is presented THEN the system SHALL CONTINUE TO accept it only after Cognito JWKS verification. An unverified `sub` is never used as a key.
