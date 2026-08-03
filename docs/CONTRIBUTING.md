# Contributing

## Getting Started

1. Clone the repository
2. Install dependencies: `npm install`
3. Start Amplify sandbox: `npx ampx sandbox`
4. Serve frontend: `npx serve frontend`
5. Read `docs/AI_CONTEXT.md` and `docs/AI_RULES.md`

## Development Workflow

1. Create a feature branch from `main`
2. Make changes following conventions in `AI_RULES.md`
3. Update affected documentation in `docs/` (incremental — one file per change area)
4. Test manually (see `TESTING.md`)
5. Open a pull request

## Code Style

### Frontend (JavaScript)

- ES modules with `import`/`export` or IIFE pattern
- kebab-case file names
- No framework — vanilla JS only
- Match existing component patterns

### Backend (Python)

- Python 3.10 compatible
- snake_case for functions and variables
- Flat module structure under `api/`, `services/`, `agents/`
- Return `{ success, ... }` envelopes

### Infrastructure (TypeScript)

- CDK constructs in `amplify/backend.ts`
- Follow existing stack organization

## Documentation Requirements

When changing code, update only the affected doc(s):

| Change Area | Update |
|-------------|--------|
| API endpoint | `API_REFERENCE.md`, `ENDPOINTS.md` |
| Auth flow | `AUTH.md` |
| Database | `DATABASE.md`, `SCHEMA.md` |
| AWS resources | `AWS.md`, `INFRASTRUCTURE.md` |
| Architecture | `ARCHITECTURE.md`, `AI_CONTEXT.md` |
| Any change | `CHANGELOG.md` |

## Pull Request Guidelines

- Keep PRs focused and small
- Include test plan in PR description
- No secrets in diff
- Update docs for behavioral changes
- Follow commit message style: imperative mood, concise

### PR Template

```markdown
## Summary
- What changed and why

## Test plan
- [ ] Manual test steps
- [ ] Affected docs updated
```

## Branch Naming

| Pattern | Purpose |
|---------|---------|
| `feature/<description>` | New features |
| `fix/<description>` | Bug fixes |
| `docs/<description>` | Documentation only |
| `infra/<description>` | Infrastructure changes |

## Files to Avoid Modifying

- `amplify/data/resource.ts` — Amplify scaffold, not in use
- `database_schema.sql` — requires migration plan
- `cognito-config.js` — only with Cognito console changes

## Questions

Refer to `docs/AI_CONTEXT.md` for architecture questions or open an issue on GitHub.
