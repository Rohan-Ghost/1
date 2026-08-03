# Configuration

## Frontend Configuration

### Cognito (`frontend/components/auth/cognito-config.js`)

```javascript
{
  domain: 'https://us-east-1qv5rdasn8.auth.us-east-1.amazoncognito.com',
  clientId: '3g82kingkpkr5r3tiavl3ar6p6',
  userPoolId: 'us-east-1_QV5rdAsN8',
  region: 'us-east-1',
  redirectUri: `${window.location.origin}/auth/callback.html`,
  logoutUri: `${window.location.origin}/`,
  scopes: ['openid', 'email', 'profile'],
  responseType: 'code',
  identityProvider: 'Google',
}
```

### Deploy API (`frontend/deploy/api/deploy-api.js`)

| Constant | Value | Purpose |
|----------|-------|---------|
| `API_BASE` | `/api/v1` | Backend API base path |
| `ONBOARDING_STORAGE_KEY` | `zappora_onboarding_state` | Session persistence |
| `DEPLOYMENTS_STORAGE_KEY` | `zappora_deployments` | Deployment history |
| `CONTACT_STORAGE_KEY` | `zappora_contact_sales` | Sales leads |

### Supported Values

| Category | Values |
|----------|--------|
| Countries | Australia, Canada, Germany, India, Singapore, UAE, UK, US |
| Timezones | Asia/Kolkata, Asia/Dubai, Asia/Singapore, Australia/Sydney, Europe/Berlin, Europe/London, America/New_York, America/Los_Angeles |
| Currencies | INR, USD, AED, EUR, GBP, SGD |
| Languages | English, Hindi, Arabic, German, French |

## Backend Configuration

### Auth (`zappora-backend/api/auth.py`)

| Constant | Value |
|----------|-------|
| `ACCESS_TTL_SECONDS` | 3600 (1 hour) |
| `REFRESH_TTL_SECONDS` | 2592000 (30 days) |

### Policy Engine (`zappora-backend/services/policy_engine.py`)

Blocked domains and keyword lists — see `AUTHORIZATION.md`.

### DynamoDB (`zappora-backend/services/dynamodb_service.py`)

| Constant | Value |
|----------|-------|
| Table name | `zappora-projects` |

### Bedrock (`zappora-backend/services/bedrock_service.py`)

| Constant | Value |
|----------|-------|
| Agent ID | `SUPERVISOR_AGENT` |
| Agent Alias | `TSTALIASID` |

## Infrastructure Configuration (`amplify/backend.ts`)

| Resource | Configuration |
|----------|--------------|
| DynamoDB EarlyAccess | Partition key: `email`, PAY_PER_REQUEST |
| Lambda | Python 3.10, handler: `index.handler`, asset: `zappora-backend` |
| API Gateway | REST API, `POST /signup` |

## Amplify Outputs

Generated at deploy time in `amplify_outputs.json` (gitignored):

```json
{
  "custom": {
    "signupUrl": "https://{api-id}.execute-api.{region}.amazonaws.com/prod/signup"
  }
}
```

## Configuration Change Procedure

1. Update source file or env var
2. Update relevant doc in `docs/`
3. Redeploy affected component
4. Verify in target environment
5. Update `CHANGELOG.md`

## Feature Flags (Planned)

No feature flag system exists. Recommended: AWS AppConfig or environment-based toggles.
