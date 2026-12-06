# Implementation Plan

## Overview

Tasks run in order: exploration tests that fail on the unfixed code, preservation tests that pass on it, the fix and deploy, a regression checkpoint, then live verification.

## Tasks

- [x] 1. Write exploration tests that fail on the unfixed code
  - [x] 1.1 Confirm the handler test fails on the pre-fix handler
    - Run `tests/test_routes_sf2_generate.py` against the pre-fix `routes_sf2.py` (version at commit `e144a12`) in a temporary copy, without touching the working tree
    - Result: all 4 tests fail on the pre-fix handler (the module has no async starter), including the default-async test
    - _Requirements: 1.1, 1.2, 2.1, 2.2_
  - [x] 1.2 Add a front-end test for the legacy header setters
    - Create `tests/test_frontend_home_header.py` asserting `setLoggedInUI` and `setLoggedOutUI` return early when the legacy elements are absent and do not dereference `getElementById` results directly
    - Result: fails against the committed `index.html` (no guard, direct dereference)
    - _Requirements: 1.3, 2.4_

- [x] 2. Write preservation tests that pass on the unfixed code
  - [x] 2.1 Add front-end preservation checks
    - In `tests/test_frontend_home_header.py`, assert `zapporaGenerate` still opens `loginModal` for unauthenticated users, `index.html` still uses the shared header component, and `frontend/preview/s.html` keeps its own `loggedOutState` and `loggedInState`
    - Confirm these pass on the current files
    - _Requirements: 3.3, 3.7_
  - [x] 2.2 Confirm backend preservation tests pass
    - Run the sync-flag, 402 and 500 cases in `tests/test_routes_sf2_generate.py` plus `tests/test_sf2_routing.py`
    - _Requirements: 2.3, 3.1, 3.2, 3.6_

- [ ] 3. Implement the fix
  - [x] 3.1 Fix the legacy header setters in `frontend/index.html`
    - The shared header component already renders the account UI, so no markup is added
    - Make `setLoggedInUI` and `setLoggedOutUI` return early when the legacy elements are absent
    - _Requirements: 1.3, 2.4_
  - [ ] 3.2 Apply the Amplify redirect rules to the new app (requires explicit user approval and working AWS access)
    - Cause confirmed: `/home/` returns 404 and `/` does not redirect, because `config/amplify-hosting-redirects.json` was not applied to app `d20ks08p3jxezc`
    - The default app ID in `scripts/configure-amplify-home-route.ps1` is corrected; run it only after approval, then re-check `/home/`, `/login` and `/`
    - _Requirements: 1.4, 2.5_
  - [x] 3.3 Correct the deploy target
    - Confirm the Lambda integrated with API `6oz1e82lv9` in account `343665659284`, then update `scripts/deploy-lambda-umb7hbo965.ps1` (function name, API reference, split-Lambda list) so it deploys to that function
    - Confirm the SF1 state machine name and `PREVIEW_STATE_MACHINE_NAME` env value match what exists in the account
    - _Requirements: 1.1, 2.6_
  - [x] 3.4 Deploy the platform Lambda (requires explicit user approval and working AWS access)
    - Deploy `zappora-backend` to the confirmed function
    - Deployed to `zappora-platform-api` on 6 Dec 2026 (approved). Rollback point: Lambda version 1. The first attempt failed to import (stock razorpay needs `pkg_resources`) and was rolled back within about 2 minutes; the second build with the patched `razorpay/client.py` and `workers/` succeeded
    - _Requirements: 1.1, 1.2, 2.1, 2.2_
  - [x] 3.5 Verify the exploration tests now pass
    - Run `tests/test_routes_sf2_generate.py` and `tests/test_frontend_home_header.py` and confirm all pass
    - _Requirements: 2.1, 2.2, 2.4_

- [x] 4. Checkpoint - run the regression suite
  - Ran each test file separately (a single full run hangs on network-dependent tests). Of 29 files, 18 pass (including the new ones), 8 fail or error and 3 time out, with identical results on baseline commit `e144a12`, so they are pre-existing and not caused by this fix
  - Ask the user if questions arise

- [ ] 5. Verify live and update docs
  - [x] 5.1 Verify the live endpoint
    - `POST https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/generate` with a valid Bearer token returns 200 with a `jobId` in under 29 seconds
    - _Requirements: 2.1, 2.2, 2.6_
  - [ ] 5.2 Verify the browser flow (API-level end-to-end verified 6 Dec: generate 200, status completed with previewUrl, proxy serves the generated page; a click-through in the browser is still to do)
    - On `https://zappora.co/home`, click Generate App, confirm the redirect to `preview.html?jobId=…`, that the preview loads, and that the console shows no `classList` error or `home/` 404
    - Confirm an error case (for example a blocked prompt) shows the message and re-enables the button
    - _Requirements: 2.3, 2.4, 2.5, 3.4, 3.5_
  - [ ] 5.3 Update documentation
    - Update `docs/DEPLOYMENT.md` with the correct deploy target and the `USE_SYNC_GENERATE` flag
    - _Requirements: 2.6_

## Notes

- Task 3.4 is a production Lambda deploy. It needs your explicit approval and working AWS access (the MCP token is expired and ws * shell commands are denied).
- The resource names in the config, the deploy script and the steering docs disagree in places. Task 3.3 reconciles them against the live account before any deploy.
- This list covers the 503 and the two home-page defects. The Tailwind CDN console warning is out of scope.
- SF1 preview pipeline fixed 6 Dec 2026: the generator and deployer Lambdas ran the platform API code. The generator now uses `sf1.preview_generate_handler.handler` (Opus 4.6 plans, Sonnet 4.6 writes the HTML, 32k-token budget, 900 s timeout); the deployer uses `sf1.preview_deploy_handler.handler` and reads `$.generation.result`; the SF1 input is a single object; the status route reads `previewUrl` from `$.deploy`. Rollback points: generator and deployer version 1, platform API version 2.
