# Design: Step 9 "Failed to fetch" (platform outage, CSP, consumer handler)

## Overview

On Step 9 of the deploy wizard, the "Failed to fetch" error had three causes. Two were hotfixed live on 2026-12-08 at about 19:25 UTC. This design makes all three fixes durable in code, so the next run of the deploy script cannot bring them back.

## Glossary

- **Platform Lambda**: `zappora-platform-api`, behind HTTP API `6oz1e82lv9`.
- **Consumer Lambda**: `zappora-sf2-trigger`, fed by SQS `zappora-sf2-deploy-queue`, handler `sf2_queue_consumer.handler`.
- **Razorpay patch**: the repo's edited `zappora-backend/package/razorpay/client.py`, which returns a static version instead of calling `pkg_resources`.
- **Target platform**: the Lambda runtime, Linux x86_64 with CPython 3.12.

## Bug Details

| # | Defect (bugfix.md) | Evidence |
|---|-------------------|----------|
| A | 1.1, 1.2: platform Lambda returns 500 on every request | CloudWatch `/aws/lambda/zappora-platform-api`: `Runtime.ImportModuleError: No module named 'pkg_resources'` from 18:59 UTC. Live OPTIONS returned `500 {"message":"Internal Server Error"}`. The API Gateway `CorsConfiguration` was correct (origins `zappora.co`, `www.zappora.co`). |
| B | 1.3: Razorpay risk-detection script blocked | Every platform CSP source lists `https://checkout.razorpay.com` but not `https://cdn.razorpay.com` in `script-src`. |
| C | 1.4: consumer would fail on the first payment event | The handler was switched to `sf2_queue_consumer.handler`, but the consumer's code (`CodeSha256 yhQWoe…`, 2026-12-02) predates the module. |
| D | 1.5: deploy script is unsafe | It rebuilds `package/` with the host interpreter (Windows, Python 3.14). It omits `sf2_queue_consumer.py`. It aborts on missing Lambdas `zappora-deploy-api` and `sf2-hybrid-pipeline` after it has already replaced the platform code. |

## Expected Behavior

- The platform Lambda imports cleanly. OPTIONS `/payments/create-order` from an allowed origin returns 2xx with the allow headers (2.1, 2.2).
- Razorpay Checkout loads on `zappora.co` and on generated tenant pages without CSP errors (2.3).
- The consumer processes payment events and the DLQ stays empty (2.4).
- The deploy script produces a target-platform package with the Razorpay patch and `sf2_queue_consumer.py`. It updates only Lambdas that exist and fails before changing anything if validation fails (2.5). It smoke-tests the result (2.6).
- Everything in bugfix.md section 3 is unchanged.

## Hypothesized Root Cause

These causes are confirmed, not hypotheses.

1. `deploy-lambda-umb7hbo965.ps1` deletes `zappora-backend/package/` and runs `pip install -t package`. That replaces the committed Razorpay patch with the upstream file, which runs `import pkg_resources` at module load. The Lambda Python 3.12 runtime does not include `setuptools`, so `index` fails to import. Commit `dc06fce` then captured the regressed file.
2. pip resolves wheels for the host. On Windows with Python 3.14, packages with native code (for example `cryptography`) get Windows binaries, which cannot load on Lambda.
3. The CSP allow-list predates Razorpay Checkout's risk-detection bundle on `cdn.razorpay.com`.
4. The consumer handler was changed with a config-only update, and its code was never redeployed.

### Hotfix applied (live)

1. Restored the Razorpay patch from commit `768f927`. It is staged in git, not committed.
2. Built `lambda/zappora-unified-hotfix-20261209-py312.zip` (20,166,623 bytes) with `pip --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --only-binary=:all:`, applied the patch, and added `sf2_queue_consumer.py`.
3. Deployed the zip to both Lambdas and set `SF2_STATE_MACHINE_ARN_V2` on the consumer.
4. Verified: live OPTIONS returns 204 with `Access-Control-Allow-Origin: https://zappora.co`. An unauthenticated POST returns the app's 401. The consumer smoke invoke returns `{"batchItemFailures": []}`. Both the queue and the DLQ are empty.

## Fix Implementation

### Key decisions

- **Patch Razorpay at build time instead of adding `setuptools`.** `pkg_resources` is deprecated, newer setuptools versions remove it, and it adds about 1 MB. The repo already chose the static-version patch.
- **Build for the target platform.** pip runs with the flags above. The build fails if any `.pyd` or `win_amd64` file is present.
- **Write the zip with Python `zipfile`** so archive paths always use forward slashes.
- **Resolve targets first.** The script checks each Lambda with `get-function` before uploading and skips missing optional targets with a warning.
- **Smoke-test after deploy, and fail loudly.**
- **CSP change:** add only `https://cdn.razorpay.com` to `script-src`. No other directive changes. `connect-src` and `frame-src` already cover `api.razorpay.com`, `lumberjack.razorpay.com`, and `checkout.razorpay.com`.

### Architecture

```mermaid
flowchart LR
  B[build_lambda_package.py] -->|manylinux cp312 wheels + source + razorpay patch| V{validate_package}
  V -->|ok| Z[zip] --> S3[(cdk assets bucket)]
  V -->|fail| X[abort before upload]
  S3 --> P[zappora-platform-api]
  S3 --> C[zappora-sf2-trigger]
  P --> SM{{OPTIONS create-order 2xx}}
  C --> SC{{malformed SQS record dropped}}
```

### Changes by file

- **`scripts/build_lambda_package.py` (new)**
  - `build(output_zip: Path) -> Path` installs `requirements.txt` for the target platform. It copies the source directories, the root modules (`index.py`, `router.py`, `sf2_trigger.py`, `sf2_sqs_consumer.py`, `sf2_queue_consumer.py`), and `config/plan-architecture.json`. It then applies the Razorpay patch, calls `validate_package`, and writes the zip.
  - `validate_package(build_dir: Path) -> None` raises `RuntimeError` if `index.py` or `sf2_queue_consumer.py` is missing, if `razorpay/client.py` imports `pkg_resources`, or if any Windows binary is present.
- **`scripts/deploy-lambda-umb7hbo965.ps1`**
  - Calls the build script instead of running pip inline.
  - Prints the current code location of each target for rollback before it updates anything.
  - Updates `zappora-platform-api` (code and env). It also updates `zappora-sf2-trigger` (code, env, handler `sf2_queue_consumer.handler`).
  - Skips optional targets that do not exist, never modifies IAM roles, and never prints env values.
  - Runs both smoke checks and exits non-zero on failure.
- **`zappora-backend/package/razorpay/client.py`**: commit the restored patch.
- **CSP sources**: `customHttp.yml`, `config/amplify-custom-headers.json`, `infra/cloudfront-response-headers-policy.json`, and `zappora-backend/services/html_completeness.py::_production_csp()` each get `https://cdn.razorpay.com` added to `script-src`.

### Error handling

- If validation fails, the script stops before any S3 upload or Lambda update.
- If a smoke check fails, the script exits non-zero and prints the log group name and the previous code location for rollback.

### Deployment approvals

The Amplify custom headers, the CloudFront response headers policy, and the Lambda deploy are all production changes, so each needs explicit approval. They create no new resources. The smoke checks add about two Lambda invocations per deploy, so the cost change is negligible.

## Correctness Properties

Generated-input testing does not fit this change (packaging, header config, deployment). Each statement below is universal, and deterministic example tests check it.

### Property 1: Razorpay hosts allowed in every CSP source

For every platform CSP source in the repo, `script-src` includes both `https://checkout.razorpay.com` and `https://cdn.razorpay.com`, and every directive other than `script-src` is unchanged.

**Validates: Requirements 2.3, 3.4**

### Property 2: Accepted packages are Lambda-loadable

For every build directory that `validate_package` accepts, `index.py` and `sf2_queue_consumer.py` are present, `razorpay/client.py` does not import `pkg_resources`, and no Windows binary is present.

**Validates: Requirements 2.1, 2.4, 2.5**

### Property 3: Preflight succeeds only for allowed origins

For every OPTIONS request to `/payments/create-order`, the router returns 204 and echoes the origin only if it is allowed.

**Validates: Requirements 2.2, 3.3**

## Testing Strategy

- **Exploration (fails before the fix):** `tests/test_csp_razorpay.py` checks for `cdn.razorpay.com` in all four CSP sources. `tests/test_build_lambda_package.py` checks that `validate_package` rejects each bad build tree. Both use temporary directories, with no network or AWS calls.
- **Preservation (passes before the fix):** router tests cover OPTIONS with an allowed origin and an unknown origin. CSP tests assert that `object-src 'none'`, `frame-ancestors`, and the existing `script-src` hosts are still present.
- **Regression:** the existing 23 payment-store, create-order, and queue-consumer tests still pass.
- **Smoke (live, after deploy):** the OPTIONS check, the consumer malformed-record invoke, a Razorpay test-mode checkout on Step 9 with no CSP or CORS errors, one `pay-<id>` execution in RUNNING, and an empty DLQ.
