# Implementation Plan: Fix Step 10 "Missing the key user_id in the item"

## Overview

This task plan implements the bugfix for the Step 10 "Missing the key user_id" error. The fix ensures `user_id` from the JWT (stored in the payment record) is properly passed through to the SF2 pipeline payload.

## Tasks

- [x] 1. Update `_build_deployment_payload` in `zappora-backend/api/razorpay_webhook.py`
  - _Requirements: 2.1_
  - Add `user_id: notes.get("user_id") or notes.get("userId")` to the returned dictionary

- [x] 2. Update `_tenant_id_from_project` in `zappora-backend/tenant_runtime/provisioner.py`
  - _Requirements: 2.2_
  - Swap `ir.get("userId")` and `ir.get("projectId")` so `userId` is checked first

- [x] 3. Write `tests/test_razorpay_webhook.py::test_build_deployment_payload_includes_user_id`
  - _Requirements: 2.1_
  - Creates a Razorpay webhook event with `notes = { user_id: "user_abc" }`
  - Verifies deploy payload includes `"user_id": "user_abc"`

- [x] 4. Update `tests/test_provisioner.py::test_tenant_id_from_project_prefers_user_id`
  - _Requirements: 2.2_
  - Creates a project with empty `user_id` and IR with `"userId": "jwt_user_123"`
  - Verifies `_tenant_id_from_project` returns `"jwt_user_123"`

- [x] 5. Run existing tests to verify no regressions
  - _Requirements: 3.2_
  - `python -m pytest tests/test_create_order_payment_save.py -v`
  - `python -m pytest tests/test_payment_store.py -v`
  - `python -m pytest tests/test_sf2_queue_consumer.py -v`

- [x] 6. Deploy to staging and verify payment flow
  - _Requirements: 2.3_
  - Run `scripts/deploy-lambda-umb7hbo965.ps1`
  - Run `scripts/deploy-sf2-distributed.ps1`
  - Complete Razorpay test-mode checkout on Step 9
  - Verify SF2 execution starts
  - Verify `zappora-tenants` table has tenant record with `tenant_id`

## Notes

- Tasks 1-2 must complete before tasks 3-4 (tests depend on implementation)
- Task 5 runs after tasks 1-4 to verify no regressions
- Task 6 is the final deployment step with manual smoke testing