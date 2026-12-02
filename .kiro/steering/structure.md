---
inclusion: always
---

# Zappora — Project Structure

## Top Level

```
zappora-backend/   Platform Lambda source (the core backend)
frontend/          Static platform UI (HTML/CSS/JS, no build step)
infra/             CDK (TypeScript), Step Functions ASL, CodeBuild, MCP, policies
config/            aws-production.json, plan-architecture.json (resource source of truth)
docs/              Extensive docs (ARCHITECTURE, API_REFERENCE, AUTH, AWS_INFRASTRUCTURE, …)
scripts/           PowerShell/Python deploy + ops scripts
tests/             Python unit tests (pytest, mock AWS)
sf1-lambdas/       SF1 preview pipeline Lambdas
amplify/           Amplify Gen2 backend definitions
services/          (root) platform frontend supporting services
```

Note: the repo root also contains many one-off `tmp-*.json`, `*_log.txt`, and `fix_*.py` debug artifacts — do not treat these as part of the architecture; do not add more.

## zappora-backend/ (the real backend)

```
index.py               Lambda handler entry
router.py              method+path dispatch with CORS echo
api/                   Platform API logic (auth, projects, billing, create_order, razorpay_webhook, …)
handlers/              Route handlers: unified_handler.py → routes_<domain>.py
services/              Infrastructure wrappers only (dynamodb, s3, cognito, amplify, bedrock, stepfunctions, …) — no business logic
tenant_runtime/        Generated-app runtime: api.py, auth_rbac.py, provisioner.py, cognito_provisioner.py, repository.py, seed_data.py, integrations/
sf2/                   Production generation pipeline (orchestrator, monorepo_codegen, quality gates, stages/)
sf1/                   Preview pipeline modules
agents/                Bedrock agent invocation wrappers
compliance/            Domain packs, governance checks (domain_packs.py)
identity/              Identity glue
provisioning/          Provisioning utilities (e.g. eas_ios_builder)
compilers/, schema/, store/, workers/, infra/, package*, config/  Supporting modules
```

## Boundaries (dependency rules)

- `services/` must not import from `handlers/` or `agents/`.
- `tenant_runtime/` must not import platform `api/` or `agents/`.
- `sf2/` stages must not write tenant DynamoDB tables directly — use `tenant_runtime/provisioner.py`.
- No circular imports between `services/`, `sf2/`, `tenant_runtime/`.

## Naming & File Placement

- Platform handlers: `handlers/routes_<domain>.py`; platform logic: `api/<resource>.py`
- Shared wrappers: `services/<service>_service.py` or `<service>_client.py`
- Tenant logic: `tenant_runtime/<module>.py`
- SF2 stages: `sf2/<module>.py` (distributed stage Lambdas packaged via `sf2/package-distributed/`)
- Tests mirror source: `tests/test_<module>.py`
- Python: `snake_case` modules/functions, `PascalCase` classes, `SCREAMING_SNAKE_CASE` env vars and DynamoDB entity types
- Lambda names: `zappora-<purpose>` or `sf2-stage-<name>`

## Key Config Files

- `config/aws-production.json` — resource IDs/ARNs (source of truth; never hardcode these in source)
- `config/plan-architecture.json` — client stack / architecture selection
- `.env.example` — full env var catalog (secrets stay in Lambda env, never committed)
- `amplify.yml` — Amplify build (frontend only; no Next.js build for the platform UI)
