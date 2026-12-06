# Generate 503 Redirect Failure Bugfix Design

## Overview

On the home page, clicking **Generate App** calls `POST {platform-api}/generate`. The live endpoint returns HTTP 503, so the browser never reaches the redirect to `preview.html`. The old handler ran `generate_project()`, which calls Bedrock synchronously for 60 to 90 seconds. The API Gateway HTTP API integration limit is a fixed 29 seconds, so the gateway cuts the request off before a `jobId` can be returned.

Commit `24940ca` already changed `routes_sf2._handle_generate` to start the async SF1 preview pipeline by default and return a `jobId` at once. That change is correct, but the live 503 shows the Lambda behind API `6oz1e82lv9` still runs the old synchronous handler. Git push does not deploy.

Two unrelated home-page front-end defects ride along: the header elements `loggedOutState` and `loggedInState` are missing from `index.html`, so `setLoggedInUI` throws a `TypeError`, and a request for `home/` returns 404.

Key decisions:
- **Async over timeout tuning.** The 29-second limit cannot be raised. The Lambda timeout (300s) and Bedrock read timeout (300s) are already sufficient for background work and stay unchanged.
- **Reuse the existing SF1 path.** `/generate` delegates to `_handle_preview_generate_sf1` rather than adding a second async implementation.
- **Front-end fix is additive.** Add the header markup the script already expects (as `frontend/preview/s.html` has) and guard DOM lookups.

## Glossary

- **Bug_Condition (C)**: A `POST /generate` request handled by the deployed Lambda whose work exceeds 29 seconds, or a home-page load for which the header elements or `home/` resource are missing.
- **Property (P)**: The desired behavior: `/generate` returns 200 with a `jobId` inside 29 seconds, and the home page loads without console errors.
- **Preservation**: Existing behavior that must not change (sync flag, 402 upgrade path, login gate, preview polling, CSP/CORS, `/api/v1/preview/generate`).
- **`_handle_generate`**: The `/generate` handler in `zappora-backend/handlers/routes_sf2.py`.
- **`_handle_preview_generate_sf1`**: The function in `zappora-backend/handlers/routes_preview.py` that starts the SF1 Step Function and returns a `jobId`.
- **SF1**: The preview Step Functions pipeline.

## Bug Details

### Bug Condition

The bug shows up when a logged-in user submits Generate App and the deployed `/generate` handler performs synchronous Bedrock work. It also shows up on every home-page load for the header and `home/` defects.

```
FUNCTION isBugCondition(input)
  INPUT: input of type Request | PageLoad
  OUTPUT: boolean

  IF input is Request AND input.path == "/generate" AND input.method == "POST"
     RETURN deployedHandlerRunsSynchronousBedrock() AND estimatedDuration(input) > 29s
  IF input is PageLoad AND input.page == "/home"
     RETURN NOT exists(#loggedOutState) OR NOT exists(#loggedInState) OR requests("home/") == 404
  RETURN false
END FUNCTION
```

### Examples

- Logged-in user submits a gym-app prompt: gateway returns 503 after about 29s, alert "Failed to generate app ... HTTP 503", no redirect. Expected: 200 with `jobId`, redirect to `preview.html?jobId=…`.
- Authenticated user loads `/home`: `setLoggedInUI` throws `TypeError: Cannot read properties of null (reading 'classList')`. Expected: header renders the account state.
- Any visitor loads `/home`: a request for `home/` returns 404. Expected: no 404.
- Blocked-vertical prompt: expected 402 (unchanged, not a bug case).

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- `USE_SYNC_GENERATE=true` still runs the synchronous `generate_project` path.
- Upgrade-required prompts still return 402 with details and without a `status_code` key.
- Unauthenticated users still get the login modal and no API call.
- `preview.html?jobId=…` still polls status and loads the preview iframe.
- Existing CSP and CORS configuration still allows platform API calls from `https://zappora.co`.
- `POST /api/v1/preview/generate` still starts SF1 and returns a `jobId`.
- `frontend/preview/s.html` keeps its own header elements.

**Scope:** All inputs that do not meet the bug condition are unaffected.

## Hypothesized Root Cause

1. **Fix not deployed (confirmed by symptom).** The committed handler is async, but the live endpoint still returns 503 after about 29s, which is the old synchronous behavior. Git push does not update Lambda. The prior deploy attempt timed out and could not be verified (`zappora-deploy-api` was not found in this account).
2. **Wrong deploy target (likely).** `scripts/deploy-lambda-umb7hbo965.ps1` targets `Order-Creation-Lambda` on API `umb7hbo965`, while the frontend calls API `6oz1e82lv9`, whose Lambda per `config/aws-production.json` is `zappora-platform-api`. Deploying to the old function would not change the live path.
3. **Legacy header code (confirmed).** `index.html` now loads the shared header component (`components/website-header-loader.js`), which renders its own log in / account controls. The old `setLoggedInUI` / `setLoggedOutUI` functions still run on page load and look up `loggedOutState`, `loggedInState`, `userMenuBtn` and `userEmailDisplay`, which no longer exist on this page (`preview/s.html` still has them). `getElementById` returns null and `.classList` throws.
4. **Amplify redirect rules not applied to the new app (confirmed by live requests).** `https://zappora.co/home/` returns 404, and `https://zappora.co/` returns 200 with the page instead of the 301 to `/home`. The rules in `config/amplify-hosting-redirects.json` are applied through Amplify app settings by `scripts/configure-amplify-home-route.ps1`. That script defaulted to the old app ID `d20kfrefzf4l9a`, and the recreated app is `d20ks08p3jxezc`, so the rules were not carried over.
5. **Possible second failure after deploy.** Even with the async handler live, SF1 start could fail if the state machine name in config does not match the deployed one (`zappora-sf1-preview-pipeline` in config vs. `sf1-zappora-preview-pipeline-final` in steering). This would surface as a 500, not a 503, and is checked during live verification.

## Fix Implementation

### Changes Required

**File**: `zappora-backend/handlers/routes_sf2.py` (already committed in `24940ca`)
- `_handle_generate` defaults to `_handle_preview_generate_sf1`, keeps the sync path behind `USE_SYNC_GENERATE`, maps `status_code` to the HTTP status, and returns a generic 500 on exceptions. Re-check only; change it again only if verification shows a defect.

**Deploy (needs your approval and working AWS access)**
- Confirm the Lambda integrated with API `6oz1e82lv9` in account `343665659284`, then deploy `zappora-backend` to that function. Update the deploy script's function name and API reference if they are stale.
- Confirm the SF1 state machine name and the Lambda's `PREVIEW_STATE_MACHINE_NAME` / ARN env values match what exists in the account.

**File**: `frontend/index.html`
- Make `setLoggedInUI` and `setLoggedOutUI` return early when the legacy elements are absent, and guard the inner lookups. The header component already provides the account UI, so no header markup is added (adding it would show two account menus).

**Amplify hosting (needs your approval and AWS access)**
- Apply `config/amplify-hosting-redirects.json` to app `d20ks08p3jxezc` with `scripts/configure-amplify-home-route.ps1` (its default app ID is now corrected). This restores `/home/`, `/login`, `/signup` and the `/` to `/home` redirect.

**Docs**: update `docs/DEPLOYMENT.md` if the deploy target or env flags change.

## Testing Strategy

### Validation Approach

Write a test that fails on the old handler, confirm the preserved behaviors pass on both old and new code, then verify live after deploy. Property-based testing is not used: the behavior is request routing, a deployment and static HTML, so example-based tests and live verification fit better.

### Exploration Test (fix checking)

Unit test in `tests/test_routes_sf2_generate.py`: with `USE_SYNC_GENERATE` unset, `_handle_generate` calls the SF1 starter, returns 200 with a `jobId`, and does not call `generate_project`. This fails on the pre-fix handler, which always called `generate_project`.

### Preservation Tests

- `USE_SYNC_GENERATE=true` calls `generate_project`.
- Upgrade-required returns 402 and no `status_code` key in the body.
- An exception returns 500 and no internal detail in the body.
- `tests/test_sf2_routing.py` still passes.

### Unit and Manual Front-End Checks

- Load `/home` logged out and logged in: no `classList` TypeError, no `home/` 404, header renders both states.

### Integration and Live Verification

- After deploy, `POST /generate` on `https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com` with a valid Bearer token returns 200 with a `jobId` in under 29 seconds.
- Click Generate App on `https://zappora.co/home` and confirm the redirect to `preview.html?jobId=…` and that the preview loads.
- Confirm `POST /api/v1/preview/generate` and the preview status polling still work.
