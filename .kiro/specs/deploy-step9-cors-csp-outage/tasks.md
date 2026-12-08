# Implementation Plan

## Overview

Make the live hotfix durable, fix the Razorpay CSP, and harden the Lambda deploy path. The steps run in order: exploration tests, then preservation tests, then the fix, then regression and live verification.

## Tasks

- [ ] 1. Write exploration tests that fail on the current code
  - [ ] 1.1 Add `tests/test_csp_razorpay.py` asserting that `script-src` allows `https://cdn.razorpay.com` in `customHttp.yml`, `config/amplify-custom-headers.json`, `infra/cloudfront-response-headers-policy.json`, and `services/html_completeness._production_csp()`
    - Run it and confirm it fails before the fix
    - _Requirements: 1.3, 2.3_
  - [ ] 1.2 Add `tests/test_build_lambda_package.py` for `validate_package`: it rejects a tree whose `razorpay/client.py` imports `pkg_resources`, a tree without `sf2_queue_consumer.py`, and a tree with a `.pyd` file, and accepts a valid tree (temp dir, no network)
    - Run it and confirm it fails before the build module exists
    - _Requirements: 1.1, 1.4, 1.5, 2.5_

- [ ] 2. Write preservation tests that pass on the current code
  - [ ] 2.1 Add router tests: OPTIONS `/payments/create-order` from `https://zappora.co` returns 204 with that origin echoed; an unknown origin is not echoed
    - _Requirements: 2.2, 3.3_
  - [ ] 2.2 In `tests/test_csp_razorpay.py`, assert that `object-src 'none'`, `frame-ancestors`, and the existing `script-src` hosts are still present
    - _Requirements: 3.4_

- [ ] 3. Fix the Lambda build and deploy path
  - [ ] 3.1 Create `scripts/build_lambda_package.py` with `build()` and `validate_package()` (manylinux2014_x86_64, cp312, `--only-binary=:all:`, Razorpay patch, include `sf2_queue_consumer.py`, zip with forward-slash paths)
    - _Requirements: 1.5, 2.5_
  - [ ] 3.2 Update `scripts/deploy-lambda-umb7hbo965.ps1` to call the build script and check that targets exist before uploading. It also prints the previous code location, sets handler `sf2_queue_consumer.handler` and `SF2_STATE_MACHINE_ARN_V2` on `zappora-sf2-trigger`, and never prints env values
    - _Requirements: 2.4, 2.5_
  - [ ] 3.3 Add post-deploy smoke checks to the script: OPTIONS `/payments/create-order` returns 2xx, and the consumer malformed-record invoke returns empty `batchItemFailures`. Exit non-zero on failure
    - _Requirements: 2.1, 2.4, 2.6_
  - [ ] 3.4 Commit the restored `zappora-backend/package/razorpay/client.py` (already staged by the hotfix)
    - _Requirements: 2.1_

- [ ] 4. Fix the CSP
  - [ ] 4.1 Add `https://cdn.razorpay.com` to `script-src` in `customHttp.yml`, `config/amplify-custom-headers.json`, `infra/cloudfront-response-headers-policy.json`, and `services/html_completeness._production_csp()`
    - _Requirements: 2.3, 3.4_

- [ ] 5. Checkpoint: run the tests
  - Run `python -m pytest tests/test_csp_razorpay.py tests/test_build_lambda_package.py tests/test_payment_store.py tests/test_create_order_payment_save.py tests/test_sf2_queue_consumer.py -v` plus the router tests; all must pass
  - _Requirements: 3.1, 3.2, 3.5, 3.6_

- [ ] 6. Deploy and verify live (each step needs explicit approval)
  - [ ] 6.1 Apply the CSP with `scripts/configure-amplify-security-headers.ps1` and `scripts/configure-cloudfront-security-headers.ps1`, then invalidate CloudFront for the platform pages
    - _Requirements: 2.3_
  - [ ] 6.2 Run `scripts/deploy-lambda-umb7hbo965.ps1` and confirm both smoke checks pass
    - _Requirements: 2.1, 2.2, 2.4, 2.6_
  - [ ] 6.3 Run a Razorpay test-mode checkout on Step 9 and confirm: no CSP or CORS console errors, the payment item has `pk`/`sk`, one `pay-<id>` execution is RUNNING, and the DLQ is empty
    - _Requirements: 2.2, 2.3, 2.4, 3.1, 3.2_

- [ ] 7. Update docs
  - [ ] 7.1 Document the build script, target-platform requirement, and smoke checks in `docs/DEPLOYMENT.md`; record the `cdn.razorpay.com` CSP addition in `docs/SECURITY.md`
    - _Requirements: 2.3, 2.5_

## Notes

- The hotfix is already live, and the platform API and consumer are working. These tasks prevent the next run of the deploy script from undoing it.
- No new AWS resources are created.
