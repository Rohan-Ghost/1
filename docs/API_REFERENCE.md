# API Reference

## Base URLs

| Environment | Base URL |
|-------------|----------|
| Deploy API (planned) | `/api/v1` |
| Amplify signup | Output from `amplify_outputs.json` → `custom.signupUrl` |
| Cognito IDP | `https://cognito-idp.{region}.amazonaws.com/` |
| Cognito OAuth | `https://{domain}.auth.{region}.amazoncognito.com/oauth2/` |

## Authentication

| Endpoint Group | Auth Method |
|---------------|-------------|
| `/signup` | None |
| `/api/v1/*` (planned) | Bearer JWT (Cognito ID/Access token) |
| `POST /payments/create-order` | Bearer Cognito JWT (validated via JWKS) |
| App generation (`entry.py`) | `user_id` in body (no JWT yet) |

---

## POST /signup

**Handler:** Amplify Lambda (`amplify/backend.ts`)  
**Auth:** None

### Request
```json
{ "email": "user@example.com" }
```

### Response (200)
```json
{ "success": true }
```

### Errors
| Code | Condition |
|------|-----------|
| 400 | Missing email |
| 500 | DynamoDB write failure |

---

## POST /generate (entry.py)

**Handler:** `zappora-backend/api/entry.py`  
**Auth:** None (user_id in body)

### Request
```json
{
  "user_id": "user_abc123",
  "prompt": "Build a restaurant booking app"
}
```

### Response (200)
```json
{
  "project_id": "uuid",
  "data": "<bedrock agent output>"
}
```

### Errors
| Code | Condition |
|------|-----------|
| 400 | Missing prompt |
| 403 | Policy violation (finance/government/gaming) |
| 500 | Bedrock or DynamoDB error |

---

## POST /payments/create-order

**Handler:** `zappora-backend/api/create_order.py`  
**Auth:** `Authorization: Bearer <Cognito token>`

### Request
```json
{ "planId": "business_monthly" }
```

### Response (200)
```json
{
  "id": "order_...",
  "amount": 99900,
  "currency": "INR",
  "receipt": "rcpt_...",
  "key": "<RAZORPAY_KEY_ID>"
}
```

### Errors
| Code | Condition |
|------|-----------|
| 401 | Missing/invalid JWT |
| 400 | Missing planId, invalid JSON |
| 404 | Plan not found |
| 500 | Razorpay or DynamoDB error |

---

## POST /api/v1/onboarding

**Handler:** `projects.py` → `create_workspace` (planned wiring)  
**Auth:** Bearer JWT (planned)

### Request
```json
{
  "workspace": { "workspaceName": "...", "businessName": "..." },
  "organization": { "companyName": "...", "phone": "...", "address": "...", "country": "..." },
  "preview": { "previewUrl": "...", "prompt": "...", "generatedCode": {} }
}
```

### Response (200)
```json
{
  "success": true,
  "workspace": { "workspaceId": "ws_...", "tenantId": "tenant_...", "primaryApp": { ... } },
  "organization": { "organizationId": "org_..." }
}
```

---

## POST /api/v1/billing/trial

**Handler:** `billing.py` → `activate_trial`

### Request
```json
{
  "planId": "starter",
  "planName": "Starter",
  "paymentMethod": "Razorpay",
  "trialDays": 14,
  "coupon": "",
  "promoCode": "",
  "gstNumber": ""
}
```

### Response (200)
```json
{
  "success": true,
  "subscription": {
    "subscriptionId": "sub_...",
    "status": "trialing",
    "trialDays": 14,
    "chargeToday": 0,
    "nextBillingDate": "ISO8601"
  }
}
```

---

## POST /api/v1/deploy

**Handler:** `projects.py` → `create_deployment`

### Request
```json
{
  "workspace": { "workspaceId": "ws_...", "tenantId": "tenant_..." },
  "organization": { "organizationId": "org_..." },
  "plan": { "planId": "starter" },
  "platforms": ["web", "android"],
  "domain": { "mode": "subdomain", "name": "myapp.zappora.app" }
}
```

### Response (200)
```json
{
  "success": true,
  "deployment": {
    "deploymentId": "deploy_...",
    "status": "queued",
    "stages": [{ "id": "workspace", "label": "Workspace Created" }],
    "estimatedSecondsRemaining": 190
  }
}
```

---

## GET /api/v1/deploy/{deploymentId}

**Handler:** `projects.py` → `get_deployment_status`

### Response (200)
```json
{
  "success": true,
  "deployment": {
    "deploymentId": "deploy_...",
    "status": "deploying",
    "percent": 62,
    "stages": [{ "id": "amplify", "label": "Amplify", "status": "completed" }]
  }
}
```

---

## POST /api/v1/domains/validate

**Handler:** Planned (simulated in `deploy-api.js`)

### Request
```json
{ "domain": "myapp.zappora.app", "mode": "subdomain" }
```

---

## POST /api/v1/billing/contact-sales

**Handler:** `billing.py` → `contact_sales`

### Request
```json
{ "name": "...", "email": "...", "company": "...", "message": "..." }
```

### Response (200)
```json
{ "success": true, "lead": { "leadId": "lead_...", "status": "queued" } }
```

## Frontend Simulation

When `/api/v1` is unreachable, `deploy-api.js` provides local simulation for all deploy API endpoints using sessionStorage/localStorage. See `AI_CONTEXT.md` for details.
