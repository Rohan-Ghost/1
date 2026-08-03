# Authorization

## Overview

Zappora implements role-based access control (RBAC) at the workspace level. Production authorization uses Cognito JWT claims; workspace-level permissions are planned via the `staff_users` table.

## Roles

| Role | Level | Capabilities |
|------|-------|-------------|
| **owner** | Workspace | Full control: billing, deployments, members, settings, delete workspace |
| **admin** | Workspace | Manage deployments, domains, apps, invite members (no billing delete) |
| **staff** | Workspace | Configurable via `permissions` JSON |
| **support** | Platform | Read-only audit access, assist users |

## JWT Scopes (Mock Auth)

`auth.py` embeds scopes in access tokens:

| Scope | Grants |
|-------|--------|
| `workspace:write` | Create/update workspace |
| `deployment:write` | Trigger and monitor deployments |
| `session:refresh` | Refresh token only (refresh tokens) |

## Cognito Token Claims

Production tokens include standard Cognito claims:

| Claim | Usage |
|-------|-------|
| `sub` | User identifier |
| `email` | User email |
| `token_use` | `id` or `access` |
| `aud` / `client_id` | App client validation |

Workspace-level authorization is not yet enforced in Lambda handlers beyond authentication.

## Authorization Enforcement Points

| Layer | Current State | Target |
|-------|--------------|--------|
| Frontend route guard | Checks authentication only | Check role + permissions |
| API Gateway | None | Cognito authorizer |
| Lambda handlers | JWT validation in `create_order.py` | Per-endpoint RBAC middleware |
| DynamoDB | IAM role-based (Lambda execution role) | Fine-grained via application logic |

## Staff Permissions Model (Target)

`staff_users.permissions` JSON structure (planned):

```json
{
  "apps": ["read", "write"],
  "deployments": ["read"],
  "billing": [],
  "domains": ["read", "write"],
  "members": ["read"]
}
```

## Workspace Isolation

- Each workspace has a unique `tenant_id`
- All resources (apps, deployments, domains) scoped to `workspace_id`
- Cross-workspace access denied at application layer

## Policy Engine (Content Authorization)

Separate from user RBAC — `policy_engine.py` blocks AI generation for restricted domains:

| Domain | Blocked Keywords |
|--------|-----------------|
| finance | trading, stock, crypto, loan, bank |
| government | government, gov, public scheme |
| gaming | betting, casino, gambling |

Returns HTTP 403 from `entry.py`.

## Planned Authorization Middleware

```python
def require_role(event, allowed_roles):
    claims = validate_jwt(event)
    user_roles = get_user_roles(claims["sub"], workspace_id)
    if not set(user_roles) & set(allowed_roles):
        raise Forbidden("Insufficient permissions")
```

## Audit Trail

`audit_logs` table (target schema) records:
- Actor user ID
- Action performed
- Resource type and ID
- Metadata JSON
- Timestamp

Events to audit: auth, billing changes, domain updates, deployment triggers, member invitations.
