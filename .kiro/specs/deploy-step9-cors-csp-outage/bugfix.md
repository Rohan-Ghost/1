# Bugfix Requirements Document

## Introduction

On Step 9 (Review) of the Zappora deploy wizard at `https://zappora.co/deploy.html`, the user sees "Failed to fetch". The browser console shows two errors: a Content Security Policy (CSP) violation for the Razorpay risk-detection script, and a CORS preflight failure on `POST /payments/create-order`.

Investigation of account `343665659284` (us-east-1) found these causes:

- The CORS error is a symptom of an outage. Every request to the platform Lambda `zappora-platform-api` returns HTTP 500, including the OPTIONS preflight. The Lambda fails at import with `Runtime.ImportModuleError: No module named 'pkg_resources'`. This started after the code deploy at 2026-12-08 18:59 UTC (zip `lambda/zappora-unified-20261209002833.zip`), which was built on Windows with Python 3.14 for a Python 3.12 Lambda.
- `https://cdn.razorpay.com` is missing from `script-src` in the CSP, so Razorpay Checkout cannot load its risk-detection bundle.
- The same deploy left the SQS consumer `zappora-sf2-trigger` with handler `sf2_queue_consumer.handler` while its code package is unchanged and does not contain that module. The deploy script also does not bundle `sf2_queue_consumer.py`. Payment events would fail in the consumer and end up in the DLQ.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN any HTTP request (including OPTIONS `/payments/create-order` from origin `https://zappora.co`) reaches `zappora-platform-api` THEN the system returns HTTP 500 because the Lambda fails to import module `index` (`No module named 'pkg_resources'`)

1.2 WHEN the browser sends the CORS preflight for `POST /payments/create-order` THEN the system returns a non-OK status, so the browser blocks the request and the wizard shows "Failed to fetch"

1.3 WHEN Razorpay Checkout loads `https://cdn.razorpay.com/static/cx/razorpay-risk-detection/bundle.js` on `zappora.co` THEN the system blocks the script because `script-src` does not allow `https://cdn.razorpay.com`

1.4 WHEN a payment event reaches `zappora-sf2-deploy-queue` THEN the consumer `zappora-sf2-trigger` fails with an import error because handler `sf2_queue_consumer.handler` is configured but the module is not in its deployed package, and the message is retried and then moved to the DLQ

1.5 WHEN `scripts/deploy-lambda-umb7hbo965.ps1` runs THEN the system builds the package with the local Windows Python 3.14, omits `sf2_queue_consumer.py`, and targets Lambdas that do not exist (`zappora-deploy-api`, `sf2-hybrid-pipeline`), so the script aborts after the platform code has already been replaced

### Expected Behavior (Correct)

2.1 WHEN any HTTP request reaches `zappora-platform-api` THEN the system SHALL import successfully and return the route's normal response

2.2 WHEN the browser sends the CORS preflight for `POST /payments/create-order` from `https://zappora.co` or `https://www.zappora.co` THEN the system SHALL return a 2xx status with the matching `Access-Control-Allow-*` headers

2.3 WHEN Razorpay Checkout loads scripts from `https://cdn.razorpay.com` or `https://checkout.razorpay.com` on `zappora.co` THEN the system SHALL allow them under `script-src` and the checkout SHALL open without CSP errors

2.4 WHEN a payment event reaches `zappora-sf2-deploy-queue` THEN the system SHALL process it with `sf2_queue_consumer.handler`, start the SF2 execution once, and leave the DLQ empty

2.5 WHEN `scripts/deploy-lambda-umb7hbo965.ps1` runs THEN the system SHALL build a Python 3.12 Linux-compatible package that includes `sf2_queue_consumer.py` and `pkg_resources`, update only Lambdas that exist, and fail before replacing any code if the package cannot be built

2.6 WHEN the new platform package is uploaded THEN the system SHALL confirm that an OPTIONS and a POST request to `/payments/create-order` succeed before the deploy is reported as complete

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a payment record is written or read THEN the system SHALL CONTINUE TO use `pk = PAYMENT#<payment_id>`, `sk = PAYMENT`, and the `order-id-index` / `payment-id-index` indexes

3.2 WHEN a captured payment is confirmed THEN the system SHALL CONTINUE TO publish `SF2DeploymentRequested` to the `zappora-sf2-trigger` bus and deliver it through `zappora-sf2-deploy-queue` with idempotent execution names

3.3 WHEN a request comes from an origin outside `https://zappora.co`, `https://www.zappora.co`, or a tenant app origin THEN the system SHALL CONTINUE TO withhold CORS allow headers for that origin

3.4 WHEN a page is served from `zappora.co` THEN the system SHALL CONTINUE TO restrict `script-src` to the existing allow-list plus only the Razorpay hosts, with `object-src 'none'` and `frame-ancestors 'self'` unchanged

3.5 WHEN a Razorpay webhook or checkout confirmation arrives with an invalid signature THEN the system SHALL CONTINUE TO reject it before any write or event publish

3.6 WHEN the existing 23 payment, create-order, and queue-consumer tests run THEN the system SHALL CONTINUE TO pass
