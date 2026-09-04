# SF2 Bedrock Agent Swarm — Production Architecture

Post-payment SF2 (`sf2-production-deployment`) uses a **multi-agent swarm** powered by **Claude Opus 4.6** (`global.anthropic.claude-opus-4-6-v1`) to generate MNC-grade, domain-specific, production-ready apps for every Zappora vertical.

---

## What This Does

Instead of a single Bedrock prompt copying preview HTML, SF2 now runs a **supervisor-orchestrated agent pipeline** that:

1. **Plans** the deployment per vertical (gym, salon, restaurant, clinic, etc.)
2. **Generates** unique frontend HTML and backend tenant data
3. **Reviews** security (OWASP, DPDP, auth hardening)
4. **Validates** quality (unique UI, runtime hooks, no placeholders)
5. **Confirms** DevOps readiness (CloudFront, tenant API, monitoring)

Each agent can act as a **domain expert** — e.g. the Fitness agent thinks like a principal architect who built platforms for Cult.fit / Gold's Gym India.

---

## Agent Roster

| Agent | Role | Output |
|-------|------|--------|
| **Supervisor** | Orchestrates swarm, assigns domain expert, creates execution plan | JSON plan with briefs for each agent |
| **Frontend** | Unique MNC-grade HTML | Production `index.html` with `data-zp-action` hooks |
| **Backend** | Tenant API seed data | Services, customers, roles, payment plans, business rules |
| **Security** | AppSec review | Pass/fail + severity-rated findings; can block deploy |
| **Quality** | QA gate | Unique design, runtime wiring, accessibility checklist |
| **DevOps** | Deployment readiness | CloudFront/Amplify checklist, monitoring, rollback plan |

**Model:** `global.anthropic.claude-opus-4-6-v1` (Claude Opus 4.6)

---

## Supported Domains (All Verticals)

| Vertical | Domain Expert Persona |
|----------|----------------------|
| Fitness / Gym | Principal Gym & Fitness SaaS Architect |
| Beauty & Wellness | Principal Salon & Spa Platform Architect |
| Food & Beverage | Principal Restaurant Tech Architect |
| Healthcare | Principal Clinic Management Architect |
| Retail | Principal Retail Commerce Architect |
| Education | Principal EdTech Platform Architect |
| Field Services | Principal Field Service Operations Architect |
| Business Services | Principal B2B SaaS Architect |

Each expert defines **admin**, **employee/staff**, and **customer** capabilities per industry standards.

---

## SF2 Pipeline Integration

New and updated stages in `sf2/orchestrator.py`:

```
LoadProjectConfig
  → SegregateByPlanAndFeatures
  → ApplyPlanArchitecture
  → ComplianceZoneRouter
  → KiroSpecGeneration
  → BedrockAgentSwarm          ← NEW: Supervisor plans deployment
  → FinalizeProductionIR
  → UICompiler
  → BackendBuild               ← Uses Backend Agent seed data
  → BedrockProductionFrontend  ← Uses Frontend Agent HTML
  → BedrockAgentReview         ← NEW: Security + Quality agents
  → ApplyScaleProfile
  → ProvisionInfra
  → DeployWeb
  → BuildMobile
  → ProductionQualityGate
  → StoreReadinessGate
  → DeploymentManifest
  → BedrockAgentDevOps         ← NEW: DevOps agent post-manifest
  → DeployProduction
```

---

## Dual Runtime Mode

The swarm supports two invocation modes:

### Mode A — Converse (default, works immediately)

Uses `bedrock-runtime` Converse API with Opus 4.6 and specialized system prompts per agent role. **No AWS Bedrock Agent resources required.**

Enabled when: `SF2_BEDROCK_AGENTS_ENABLED=true` (default)

### Mode B — Managed Bedrock Agents (optional upgrade)

Uses `bedrock-agent-runtime` `InvokeAgent` when agent IDs are configured:

| Env Variable | Agent |
|--------------|-------|
| `SF2_AGENT_SUPERVISOR_ID` | Supervisor |
| `SF2_AGENT_FRONTEND_ID` | Frontend |
| `SF2_AGENT_BACKEND_ID` | Backend |
| `SF2_AGENT_QUALITY_ID` | Quality |
| `SF2_AGENT_SECURITY_ID` | Security |
| `SF2_AGENT_DEVOPS_ID` | DevOps |

Deploy managed agents: `scripts/deploy-sf2-bedrock-agents.ps1`

---

## What Gets Generated (Production Grade)

After SF2 completes with the agent swarm + production runtime (from prior work):

| Capability | Status |
|------------|--------|
| Unique UI/UX per app | Frontend Agent + high temperature Opus 4.6 |
| Multi-role auth (admin/trainer/customer) | Backend seeds + production app shell |
| Working login, dashboard, pricing CTAs | Production site bridge |
| Razorpay checkout | Production runtime + tenant payments API |
| Live tenant API (bookings, analytics) | Backend Agent seed + provisioner |
| Dark mode toggle | Production runtime |
| Security review before deploy | Security Agent (blocks on critical) |
| DevOps checklist | DevOps Agent |
| Mobile APK/Expo | Existing BuildMobile stage |

---

## Module Structure

```
zappora-backend/sf2/agents/
  registry.py          # Agent IDs, Opus 4.6 model config
  domain_experts.py    # 8 vertical expert personas
  prompts.py           # System + user prompts per agent
  base.py              # invoke_agent or Converse runner
  swarm.py             # run_production_swarm() orchestrator
  __init__.py

infra/bedrock-agents/
  sf2-agent-catalog.json
  supervisor_instruction.txt
  frontend_instruction.txt
  backend_instruction.txt
  quality_instruction.txt
  devops_instruction.txt
  security_instruction.txt

scripts/
  deploy-sf2-bedrock-agents.ps1
```

---

## Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `SF2_BEDROCK_AGENTS_ENABLED` | `true` | Enable agent swarm |
| `SF2_BEDROCK_ENABLED` | `true` | Enable Bedrock calls |
| `BEDROCK_MODEL_ID` | `global.anthropic.claude-opus-4-6-v1` | Opus 4.6 model |
| `SF2_AGENT_*_ID` | (empty) | Managed Bedrock Agent IDs |

---

## Deployment Steps

```powershell
# 1. Deploy SF2 Lambda + IAM (includes bedrock:InvokeAgent)
.\scripts\deploy-sf2-hybrid-platform.ps1

# 2. Deploy production runtime assets
.\scripts\deploy-tenant-runtime.ps1

# 3. (Optional) Create managed Bedrock Agents
.\scripts\deploy-sf2-bedrock-agents.ps1
# Copy printed env vars to sf2-hybrid-pipeline Lambda

# 4. Trigger SF2 after payment
# Razorpay webhook → sf2-production-deployment Step Function
```

---

## Security Agent Blocking

If the Security Agent sets `approved: false`, SF2 **stops before DeployWeb** with:

```json
{
  "success": false,
  "status": "failed",
  "error": "Security agent did not approve"
}
```

This prevents apps with critical OWASP findings from going live.

---

## Testing Locally

```bash
cd zappora-saas-main
SF2_BEDROCK_ENABLED=false python -m pytest tests/test_sf2_agents.py -v
```

Set `SF2_BEDROCK_ENABLED=false` to test orchestration without AWS calls.

---

## Account & Region

- **Account:** `386441242657`
- **Region:** `us-east-1`
- **Step Function:** `sf2-production-deployment`
- **Lambda:** `sf2-hybrid-pipeline`
