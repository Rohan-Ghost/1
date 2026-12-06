# Bugfix Requirements Document

## Introduction

On the Zappora home page (`/home`), a logged-in user who clicks **Generate App** sees the alert "Failed to generate app. Please try again. Detail: HTTP 503: Service Unavailable". The browser is not redirected to `preview.html`. Before the recent infrastructure changes, the same click redirected to `preview.html` immediately.

The browser console also shows two page errors on load: `TypeError: Cannot read properties of null (reading 'classList')` at `setLoggedInUI`, and a 404 for a resource at `home/`.

A code change that makes `/generate` start the async SF1 preview pipeline was committed and pushed (commit `24940ca`). The 503 persists, so that change is not yet effective for the live request path. The Tailwind CDN console warning is informational and out of scope.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a logged-in user clicks Generate App on the home page with a prompt THEN the system returns HTTP 503 from `POST /generate` and shows the "Failed to generate app" alert instead of redirecting to `preview.html`.

1.2 WHEN a `POST /generate` request takes longer than the API Gateway integration limit of 29 seconds THEN the system terminates the request with HTTP 503 and never returns a `jobId` to the browser.

1.3 WHEN the home page loads for a logged-in user THEN the system throws `TypeError: Cannot read properties of null (reading 'classList')` in `setLoggedInUI` because the elements `loggedOutState` and `loggedInState` are not present in `index.html`, so the header account state is not rendered.

1.4 WHEN the home page loads THEN the system requests a resource at `home/` and receives HTTP 404.

### Expected Behavior (Correct)

2.1 WHEN a logged-in user clicks Generate App with a valid prompt THEN the system SHALL return HTTP 200 with a `jobId` from `POST /generate` within the 29-second API Gateway limit, and the browser SHALL redirect to `preview.html?jobId=<jobId>`.

2.2 WHEN `POST /generate` is handled THEN the system SHALL start preview generation asynchronously and return the `jobId` without waiting for Bedrock to finish.

2.3 WHEN `POST /generate` cannot start generation (upgrade required, validation failure, or backend failure) THEN the system SHALL return a structured JSON error with an appropriate 4xx or 5xx status other than a gateway-timeout 503, and the home page SHALL show the error and re-enable the Generate App button.

2.4 WHEN the home page loads for a logged-in or logged-out user THEN the system SHALL render the header account state without throwing a JavaScript error.

2.5 WHEN the home page loads THEN the system SHALL NOT issue a request that returns HTTP 404 for the `home/` resource.

2.6 WHEN the fix is deployed THEN the system SHALL be verified against the live API (`https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/generate`) by a request that returns HTTP 200 with a `jobId`.

### Unchanged Behavior (Regression Prevention)

3.1 WHEN `USE_SYNC_GENERATE` is set to true THEN the system SHALL CONTINUE TO run the synchronous `generate_project` path.

3.2 WHEN a prompt belongs to a blocked vertical or requires a plan upgrade THEN the system SHALL CONTINUE TO return HTTP 402 with the upgrade details and without a `status_code` key in the body.

3.3 WHEN an unauthenticated user clicks Generate App THEN the system SHALL CONTINUE TO open the login modal and show the "Please log in or sign up" message without calling the API.

3.4 WHEN `preview.html` loads with a `jobId` THEN the system SHALL CONTINUE TO poll preview status and load the finished preview in the iframe.

3.5 WHEN the browser calls the platform API from `https://zappora.co` THEN the system SHALL CONTINUE TO allow the call under the existing Content-Security-Policy and CORS configuration.

3.6 WHEN a client calls `POST /api/v1/preview/generate` THEN the system SHALL CONTINUE TO start the SF1 pipeline and return a `jobId`.

3.7 WHEN the preview page `frontend/preview/s.html` loads THEN the system SHALL CONTINUE TO render its own `loggedOutState` and `loggedInState` header elements.
