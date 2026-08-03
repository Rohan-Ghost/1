# Authentication

## Overview

Zappora uses **Amazon Cognito** for production authentication with two login methods:

1. **Google OAuth** (PKCE flow via Cognito Hosted UI)
2. **Email/password** (Cognito USER_PASSWORD_AUTH)

A mock JWT system exists in `zappora-backend/api/auth.py` for onboarding simulation only.

## Cognito Configuration

Defined in `frontend/components/auth/cognito-config.js`:

| Setting | Value |
|---------|-------|
| Region | `us-east-1` |
| User Pool ID | `us-east-1_QV5rdAsN8` |
| App Client ID | `3g82kingkpkr5r3tiavl3ar6p6` |
| Domain | `us-east-1qv5rdasn8.auth.us-east-1.amazoncognito.com` |
| Scopes | `openid`, `email`, `profile` |
| Identity Provider | Google |
| Redirect URI | `{origin}/auth/callback.html` |

## Authentication Flows

### Google OAuth (PKCE)

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant Cognito
    participant Google

    User->>Frontend: Click "Sign in with Google"
    Frontend->>Frontend: Generate PKCE challenge + state + nonce
    Frontend->>Cognito: Redirect to /oauth2/authorize
    Cognito->>Google: Federated login
    Google->>Cognito: Authorization
    Cognito->>Frontend: Redirect to /auth/callback.html?code=...
    Frontend->>Cognito: POST /oauth2/token (code + verifier)
    Cognito->>Frontend: access_token, id_token, refresh_token
    Frontend->>Frontend: TokenManager.save()
```

**Files:** `auth-service.js`, `pkce.js`, `callback.js`, `token-manager.js`

### Email/Password

1. `AuthService.signup(email, password, name)` → Cognito `SignUp`
2. `AuthService.confirmSignup(email, code)` → Cognito `ConfirmSignUp`
3. `AuthService.loginWithEmail(email, password)` → Cognito `InitiateAuth`
4. Tokens saved via `TokenManager.save()`

### Password Reset

1. `AuthService.forgotPassword(email)`
2. `AuthService.confirmForgotPassword(email, code, newPassword)`

## Token Management

`TokenManager` (`token-manager.js`):

| Token | Storage | TTL |
|-------|---------|-----|
| Access token | sessionStorage or localStorage | Cognito default (~1h) |
| ID token | sessionStorage or localStorage | Cognito default (~1h) |
| Refresh token | sessionStorage or localStorage | Cognito default (~30d) |

- `remember=true` → localStorage; `remember=false` → sessionStorage
- `TokenManager.refresh()` exchanges refresh token for new access/id tokens
- `TokenManager.logout()` clears all stored tokens

## Backend JWT Validation

`create_order.py` validates Cognito tokens:

1. Extract Bearer token from `Authorization` header
2. Fetch JWKS from Cognito (cached per Lambda container)
3. Verify RS256 signature, issuer, expiry
4. Validate `token_use` claim:
   - `id` → check `aud` matches client ID
   - `access` → check `client_id` matches client ID

## Mock Auth (Simulation Only)

`auth.py` provides HS256 JWT for local onboarding simulation:

| Function | Purpose |
|----------|---------|
| `create_session` | Issue access + refresh tokens |
| `verify_email` | Stub verification (hardcoded code `482731`) |
| `refresh_session` | Re-issue access token |

**Warning:** Uses `JWT_SECRET` env var (default: `zappora-dev-secret`). Not for production.

## Email Verification

- **Cognito:** Required for email signup via `ConfirmSignUp`
- **Onboarding simulation:** `auth.py` returns `requiresEmailVerification: true` for email provider
- **Google OAuth:** Pre-verified (`emailVerified: true`)

## Session Lifecycle

```
Login → Store tokens → API calls with Bearer token
  → Token near expiry → TokenManager.refresh()
  → Refresh fails → Redirect to login
  → Logout → Clear storage → Redirect to landing
```

## Route Protection

- `frontend/components/auth/route-guard.js` — checks `AuthService.isAuthenticated()`
- `frontend/dashboard/dashboard-auth-guard.js` — dashboard-specific guard

## Security Notes

- PKCE prevents authorization code interception
- Nonce validation prevents replay attacks on OAuth callback
- Pending PKCE state expires after 10 minutes
- Never expose Cognito client secret (public client, PKCE-only)
