# Post-File-Save Hook

## Trigger
Fires after any file is saved in the workspace.

## Actions

### Python files in zappora-backend/
If a `.py` file under `zappora-backend/` is saved:

HOOK_INSTRUCTION: Check whether the saved Python file introduces any of the following issues and warn if found:
1. A hardcoded string that looks like a secret (patterns: `secret`, `password`, `api_key`, `token` assigned to a string literal longer than 8 characters that is not a placeholder or env var reference).
2. A bare `except:` or `except Exception:` with no logging and no re-raise.
3. Import of `api/auth.py` from `tenant_runtime/` or `services/` (layer boundary violation).
4. Import of `tenant_runtime/` from `services/` (layer boundary violation).
5. Missing `from __future__ import annotations` in a new module-level file.

Report each issue as a one-line warning. Do not block the save. Do not auto-fix.

### Payment or auth files
If the saved file is `api/auth.py`, `api/create_order.py`, `api/razorpay_webhook.py`, `tenant_runtime/auth_rbac.py`, or `tenant_runtime/api.py`:

HOOK_INSTRUCTION: Remind the engineer: "This file affects authentication or payments. Security review required before deploying. Verify: (1) no secrets hardcoded, (2) HMAC verification present and not bypassable, (3) RBAC enforcement is server-side."

### ASL Step Functions files
If a file under `infra/step-functions/` is saved:

HOOK_INSTRUCTION: Remind the engineer: "Step Functions ASL changed. This requires explicit approval before deploying to production. Run test_sf2_distributed_asl.py to validate state machine logic before proceeding."
