# Implementation Plan: Fix Step 10 "Missing the key user_id in the item"

## Overview

Write the `zappora-onboarding` partition key `user_id` from the verified Cognito `sub` and make the onboarding write non-fatal, so Step 10 always continues to `POST /deploy`.

## Tasks

- [x] 1. Write the exploration test for the missing partition key
  - `tests/test_onboarding_service.py::test_item_includes_user_id_partition_key` asserts the `PutItem` item has `user_id`
  - Fails on the unfixed `save_onboarding`, which writes only `workspace_id`
  - _Requirements: 1.1, 2.1_

- [x] 2. Write preservation tests
  - No `ONBOARDING_TABLE` is a no-op; the `POST /onboarding` response still contains the workspace
  - _Requirements: 3.1, 3.2_

- [x] 3. Fix `save_onboarding` in `zappora-backend/services/onboarding_service.py`
  - Add `onboarding_key()`; write `user_id` and `workspace_id`; catch `ClientError`, log the error code, return `False`
  - _Requirements: 2.1, 2.2, 2.3_

- [x] 4. Pass the verified user from `_handle_onboarding` in `zappora-backend/handlers/routes_deploy.py`
  - Add `_verified_user_id(event)` using `api.create_order._validate_token`; fall back to `""` on any failure
  - _Requirements: 2.1, 2.2, 3.4_

- [x] 5. Run fix-check and regression tests
  - `tests/test_onboarding_service.py` (7) plus payment-store, create-order, and queue-consumer tests: 30 passed
  - _Requirements: 2.3, 3.3_

- [ ] 6. Deploy `zappora-platform-api` with `scripts/deploy-lambda-umb7hbo965.ps1` (requires approval) and smoke-test Step 10
  - _Requirements: 2.1, 2.3_

## Notes

- `tests/test_golden_path_verticals.py`, `test_provisioner_duplicate.py`, and `test_sf2_hybrid.py::test_legacy_api_deploy_payload` fail without this change (`sf2/agents/swarm.py`: `'str' object does not support item assignment`). They are tracked separately.
