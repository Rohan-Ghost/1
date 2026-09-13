# SF2 Production Gap Checklist

**Scope:** `sf2-production-deployment` → `sf2-hybrid-pipeline` → tenant runtime + web/mobile deploy  
**Account:** `386441242657` · **Region:** `us-east-1`  
**Generated:** 2026-09-13  
**Sources:** `config/plan-architecture.json`, `compliance/domain_packs.py`, `sf2/agents/domain_experts.py`, `tenant_runtime/seed_data.py`, `frontend/runtime/production-domain-packs.js`, `sf2/feature_quality_gate.py`, `provisioning/zone_provisioner.py`

---

## How to read this doc

| Symbol | Meaning |
|--------|---------|
| 🟢 | Production-ready for core booking flow (web + API + auth) |
| 🟡 | Partial — deploys but vertical/plan promises not met |
| 🔴 | Not shippable as advertised (blocked, stub, or generic fallback only) |

| Priority | Meaning | Target |
|----------|---------|--------|
| **P0** | User-visible failure, security, or false “Success” | This sprint |
| **P1** | Plan/vertical promise unmet; blocks sales claim | Next 2–4 weeks |
| **P2** | Reliability / Well-Architected / ops | Next quarter |
| **P3** | Polish, expansion, enterprise extras | Backlog |

**Effort:** S = 1–3 days · M = 1–2 weeks · L = 2–6 weeks · XL = 6+ weeks

---

## Executive summary

| Plan | Honest production status today |
|------|--------------------------------|
| **Launch** | 🟡 Shared booking SaaS; **Fitness + Beauty** closest to ready |
| **Growth** | 🟡 Same runtime as Launch + entitlements for `ai_assistant` / `role_management` **without backend** |
| **Scale** | 🟡 Adds inventory/push/API keys/white-label flags; **no real network isolation**; Zone B verticals are labels only |

**Only 2 of 11 verticals** have dedicated UI packs + rich seeds. **6 verticals** get Bedrock prompt flavor + generic booking runtime. **3 Zone B/C verticals** require Scale but lack compliance implementation.

---

## Cross-cutting platform gaps (all plans × all verticals)

These block “production-grade reliably” regardless of domain.

| ID | Gap | Priority | Effort | Owner area | Key files |
|----|-----|----------|--------|------------|-----------|
| **X-01** | Step Function ends **Succeeded** when pipeline `success: false` | P0 | S | Infra | `infra/step-functions/sf2-production-deployment.asl.json` (`PipelineFailed` is `Pass`) |
| **X-02** | `SF2_QUALITY_GATE_STRICT=false` in deployed Lambda/CDK | P0 | S | SF2 ops | `infra/cdk/sf2-hybrid-platform.yaml`, `scripts/deploy-sf2-hybrid-platform.ps1` |
| **X-03** | Deploy API split: fixes must land on **`zappora-deploy-api`**, not only `Order-Creation-Lambda` | P0 | S | Platform | `scripts/wire-split-api-routes.ps1`, `scripts/deploy-lambda-split.ps1` |
| **X-04** | Cognito provision uses Admin APIs; Lambda IAM has SignUp/GetUser only | P0 | S | Security | `tenant_runtime/cognito_provisioner.py`, IAM role policies |
| **X-05** | Auth falls back to local SHA-256 + demo passwords (`Admin@123`) | P0 | M | Security | `tenant_runtime/api.py`, `seed_data.py`, `production-domain-packs.js` |
| **X-06** | Razorpay default test/mock; live mode not enforced at go-live | P0 | M | Payments | `tenant_runtime/integrations/razorpay_client.py`, Lambda env |
| **X-07** | Preview-first HTML not guaranteed on all code paths / agent overrides | P1 | M | Frontend SF2 | `sf2/agents/swarm.py`, `services/html_completeness.py` |
| **X-08** | Tenant DynamoDB persist failure → pipeline continues | P1 | S | Backend | `tenant_runtime/provisioner.py` |
| **X-09** | `zone_provisioner.py` returns fake VPC/KMS/WAF IDs | P1 | XL | Infra | `provisioning/zone_provisioner.py` |
| **X-10** | Launch/Growth/Scale share same DynamoDB tables + Amplify app | P1 | L | Architecture | `config/plan-architecture.json` |
| **X-11** | Observability retention (14/30/90d) is config-only, not applied | P2 | M | Ops | `zone_provisioner.py`, CloudWatch/Terraform |
| **X-12** | SF2 Lambda timeout 300s vs ASL 900s mismatch | P2 | S | Reliability | CDK + `sf2/runtime_budget.py` |
| **X-13** | Mobile: Expo source OK; installable APK often `source_only` | P1 | M | Mobile | `provisioning/mobile_builder.py`, CodeBuild |
| **X-14** | Store gate passes fake legal URLs (`*.zappora.app/legal/*`) | P2 | M | Store | `identity/app_identity.py`, store gate |
| **X-15** | WhatsApp quality gate never sends live message | P2 | S | Integrations | `sf2/feature_quality_gate.py` |
| **X-16** | Payment verify skip for `source=api_deploy` paths | P2 | S | Security | `sf2/handler.py`, ASL payment gate |

---

## Plan capability matrix

| Capability | Launch | Growth | Scale | Gap / priority |
|------------|--------|--------|-------|----------------|
| Tenant API (separate API GW) | 🟢 `a98tu4d6c9` | 🟢 `unqwouw33f` | 🟢 `ftwpksh8dj` | Same codebase; throttle config not auto-applied — **P2** |
| Core: auth, booking, CRM, payments, email, WhatsApp, maps, analytics | 🟡 | 🟡 | 🟡 | Integrations env-dependent — **X-06, X-15** |
| `ai_assistant` | 🔴 N/A | 🔴 | 🔴 | In `plan_entitlements.py` only; no SF2 module — **P1 (G-01)** |
| `role_management` | 🔴 N/A | 🔴 | 🔴 | UI add-on only; RBAC is fixed 3-role — **P1 (G-02)** |
| `inventory` | 🔴 N/A | 🔴 (add-on) | 🟡 | API exists; no vertical catalog UX — **P1 (S-01)** |
| `push` | 🔴 N/A | 🔴 (add-on) | 🔴 | `status: queued` only; no SNS/FCM — **P1 (S-02)** |
| `api_access` / `white_label` | 🔴 N/A | 🔴 | 🟡 | Hashed keys + branding JSON; no custom domain/CDN — **P1 (S-03)** |
| Compliance Zone max | A | A | B | Zone C (gov) not on Scale — **P2** |
| Isolation claim | shared | bridge | network_isolated | All shared infra — **X-09, X-10** |
| Scale profile | SP-100K | SP-1M | SP-10M | Metadata only — **X-09** |
| MFA (tenant record) | off | off | flag only | Not wired to Cognito MFA — **P2 (S-04)** |
| Mobile APK | 🟡 | 🟡 | 🟡 | **X-13** |

---

## Vertical × plan readiness matrix

Rows = verticals Zappora can classify. Columns = minimum plan required by compliance router.

**Legend per cell:** Readiness · Top gaps · Priority

### Zone A verticals (Launch / Growth / Scale)

| Vertical | Launch | Growth | Scale | Dedicated UI pack | Dedicated seeds | Domain expert prompt |
|----------|--------|--------|-------|-------------------|-----------------|----------------------|
| **Fitness** | 🟢 | 🟢 | 🟢 | 🟢 `Fitness` | 🟢 6 services | 🟢 |
| **Beauty & Wellness** | 🟡 | 🟡 | 🟡 | 🟡 labels OK, **nav still gym-shaped** | 🟢 services + staff | 🟢 |
| **Food & Beverage** | 🔴 | 🔴 | 🔴 | 🔴 → `default` pack | 🔴 2 generic services | 🟢 |
| **Retail** | 🔴 | 🔴 | 🟡 | 🔴 → `default` | 🔴 consult + delivery | 🟢 |
| **Education** | 🔴 | 🔴 | 🔴 | 🔴 → `default` | 🔴 default | 🟢 |
| **Field Services** | 🔴 | 🔴 | 🔴 | 🔴 → `default` | 🔴 default | 🟢 |
| **Business Services** | 🔴 | 🔴 | 🔴 | 🔴 → `default` | 🔴 default | 🟢 |

### Zone B verticals (Scale minimum)

| Vertical | Launch | Growth | Scale | Notes |
|----------|--------|--------|-------|-------|
| **Healthcare** | ⛔ blocked | ⛔ blocked | 🔴 | `UpgradeRequiredError` below Scale; HIPAA label only — **P1 (H-01)** |
| **Finance / Fintech** | ⛔ | ⛔ | 🔴 | PCI label only; no tokenization — **P1 (H-02)** |
| **Gaming** | ⛔ | ⛔ | 🔴 | Responsible-gaming label only — **P2 (H-03)** |

### Zone C verticals

| Vertical | Launch | Growth | Scale | Notes |
|----------|--------|--------|-------|-------|
| **Government** | ⛔ | ⛔ | ⛔ | Requires Zone C; enterprise maps to Scale — **not deployable** — **P3 (H-04)** |

---

## Detailed vertical gap checklists

### 1. Fitness — 🟢 Launch-ready (baseline reference)

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| F-01 | Dashboard nav matches domain; public site quality varies with Bedrock | All | P1 | M |
| F-02 | Biometric/QR attendance, multi-branch — expert prompt only | Growth+ | P3 | L |
| F-03 | GST invoice generation | Growth+ | P2 | M |

**Ship criteria met:** seeds, roles (owner/trainer/member), production-domain-pack, booking API.

---

### 2. Beauty & Wellness — 🟡 Launch with gaps

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| B-01 | Admin nav uses Fitness items (Trainers, Members, Classes) not Stylist/Appointment | All | **P0** | M |
| B-02 | No salon-specific dashboard KPIs wired to real analytics endpoints | All | P1 | M |
| B-03 | Retail inventory for product sales — expert feature, not implemented | Scale | P1 | L |
| B-04 | Stylist commission / package balance — not in API | Growth+ | P2 | L |
| B-05 | Public marketing HTML — preview-first helps; still agent-dependent | All | P1 | M |

**Files:** `frontend/runtime/production-domain-packs.js` (add `BEAUTY_NAV`), `tenant_runtime/seed_data.py` (already strong).

---

### 3. Food & Beverage — 🔴 Generic booking only

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| FO-01 | No `Food & Beverage` entry in `PACKS` — resolves to default | All | **P1** | M |
| FO-02 | No menu/table/reservation model — only SERVICE booking | All | **P1** | L |
| FO-03 | No KOT, delivery partner, FSSAI blocks in UI | All | P2 | XL |
| FO-04 | Seeds: 2 generic services only | All | P1 | S |

---

### 4. Retail — 🔴 Not commerce-ready

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| R-01 | No product catalog, cart, or order entities | All | **P1** | XL |
| R-02 | `inventory` module on Scale not connected to SKU UX | Scale | **P1** | L |
| R-03 | Seeds are consultation + delivery fees, not products | All | P1 | M |
| R-04 | No `Retail` pack in `production-domain-packs.js` | All | P1 | M |

---

### 5. Education — 🔴 Generic booking only

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| E-01 | No batches, fees, assignments, certificates | All | **P1** | XL |
| E-02 | No Education pack / seeds | All | P1 | L |
| E-03 | “Live classes” requires video integration — absent | Growth+ | P2 | XL |

---

### 6. Field Services — 🔴 Generic booking only

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| FS-01 | No job dispatch, technician GPS, AMC contracts | All | **P1** | XL |
| FS-02 | Maps feature exists but no field-service workflow UI | All | P1 | L |
| FS-03 | No Field Services pack / seeds | All | P1 | L |

---

### 7. Business Services — 🔴 Generic B2B portal

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| BS-01 | No projects, invoicing, timesheets beyond basic CRM | All | P1 | L |
| BS-02 | Default pack used for all “business” categories | All | P2 | M |

---

### 8. Healthcare — 🔴 Scale-only, compliance not implemented

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| H-01 | No EMR/patient record model; 2 consult services only | Scale | **P1** | XL |
| H-02 | HIPAA pack is label; no BAA workflow, audit trail, PHI encryption scope | Scale | **P0** | XL |
| H-03 | ABDM identifiers — prompt only | Scale | P3 | L |
| H-04 | Should block go-live until Zone B controls real | Scale | **P0** | M |

---

### 9. Finance / Fintech — 🔴 Scale-only, compliance not implemented

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| FI-01 | No PCI tokenization, KYC, or ledger | Scale | **P0** | XL |
| FI-02 | Payments are Razorpay checkout only — not financial product infra | Scale | P1 | XL |

---

### 10. Gaming — 🔴 Scale-only

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| GA-01 | No responsible-gaming controls (limits, self-exclusion) | Scale | P1 | L |
| GA-02 | Generic booking app inappropriate for gaming vertical | Scale | P1 | XL |

---

### 11. Government — ⛔ Not supported

| ID | Gap | Plan | Priority | Effort |
|----|-----|------|----------|--------|
| GOV-01 | Zone C requires dedicated account — not implemented | Enterprise | P3 | XL |
| GOV-02 | `normalize_plan_id("enterprise")` → Scale (Zone B max) — routing bug | All | P2 | S |

---

## Growth-plan-specific gaps

| ID | Gap | Priority | Effort | Files |
|----|-----|----------|--------|-------|
| **G-01** | `ai_assistant` in entitlements; no Bedrock chat endpoint in tenant API | P1 | L | `plan_entitlements.py`, new `tenant_runtime/ai_api.py` |
| **G-02** | `role_management` add-on; RBAC is fixed admin/trainer/customer | P1 | L | `auth_rbac.py`, dashboard UI |
| **G-03** | Growth identical to Launch in `plan-architecture.json` features | P2 | S | Product/marketing alignment |
| **G-04** | Higher throttle (2000/5000) not applied to API GW automatically | P2 | M | IaC / `configure-production` scripts |

---

## Scale-plan-specific gaps

| ID | Gap | Priority | Effort | Files |
|----|-----|----------|--------|-------|
| **S-01** | Inventory API module without SKU/stock UI per vertical | P1 | L | `tenant_runtime/extended_api.py`, dashboard |
| **S-02** | Push: `send_push` returns `queued` — no SNS Pinpoint/FCM | P1 | L | `extended_api.py` |
| **S-03** | White-label: branding JSON only; no custom domain/Route53 automation | P1 | L | `extended_api.py`, SF2 domain step |
| **S-04** | MFA flag in tenant config; Cognito MFA not enforced | P2 | M | Cognito pool policy |
| **S-05** | `api_access`: API keys work; no rate-limit tiers per key | P2 | M | API GW usage plans |
| **S-06** | `complianceZone: B` without real network isolation | P0 | XL | `zone_provisioner.py`, VPC module |
| **S-07** | `PROVISIONED` DynamoDB on SP-10M — still PAY_PER_REQUEST in plan-arch | P1 | M | `plan-architecture.json`, tables |

---

## User-selected options at checkout

What happens when a user selects features/add-ons/platforms during onboarding:

| User selection | Launch | Growth | Scale | Gap |
|----------------|--------|--------|-------|-----|
| Web | 🟢 | 🟢 | 🟢 | **X-07** HTML quality |
| Android | 🟡 Expo source | 🟡 | 🟡 | **X-13** APK |
| iOS | 🟡 source zip | 🟡 | 🟡 | CodeBuild iOS path partial |
| PWA | 🟡 | 🟡 | 🟡 | Same web artifact |
| Analytics | 🟡 | 🟡 | 🟡 | Basic endpoints; not vertical KPIs |
| Payments | 🟡 test | 🟡 | 🟡 | **X-06** |
| Booking | 🟢 | 🟢 | 🟢 | Core strength |
| CRM | 🟡 | 🟡 | 🟡 | Generic customer list |
| WhatsApp | 🟡 | 🟡 | 🟡 | Needs `WHATSAPP_*` env |
| Email | 🟡 | 🟡 | 🟡 | Needs `SES_FROM_EMAIL` |
| Maps | 🟡 | 🟡 | 🟡 | Needs place index |
| Inventory (add-on) | ⛔ / paid | ⛔ / paid | 🟡 API only | **S-01** |
| Push (add-on) | ⛔ / paid | ⛔ / paid | 🔴 stub | **S-02** |
| Role Management (add-on) | ⛔ / paid | ⛔ / paid | 🔴 stub | **G-02** |

---

## AWS Well-Architected gap summary

| Pillar | Current state | Top actions |
|--------|---------------|-------------|
| **Operational excellence** | SFN success ≠ app success; strict gate off | X-01, X-02, runbooks for deploy-api vs unified Lambda |
| **Security** | Shared tenancy; demo creds; test payments | X-04, X-05, X-06, S-06 |
| **Reliability** | Monolithic Lambda; degraded continue | X-08, X-12, SFN retries per stage |
| **Performance** | Scale profiles documented not enforced | X-09, G-04 |
| **Cost** | Shared infra good for cost, bad for Scale claims | Align marketing or build isolation |
| **Sustainability** | N/A | Low priority |

---

## Recommended engineering roadmap (priority order)

### Phase 0 — Stop false positives (1 week, P0)

1. **X-01** — ASL `Fail` state when `pipeline.result.success != true`
2. **X-02** — Enable `SF2_QUALITY_GATE_STRICT=true` in prod after soak
3. **X-03** — Document + CI: deploy `zappora-deploy-api` on every backend release
4. **X-04 / X-05** — Cognito Admin IAM + remove local-auth fallback in production
5. **B-01** — Beauty-specific admin nav (quick vertical win)

### Phase 1 — Honor Launch/Growth/Scale promises (4–8 weeks, P1)

6. **X-06** — Razorpay live enforcement in quality gate
7. **X-07 / X-13** — Harden preview-first HTML + block placeholder APKs in strict mode
8. **FO-01, R-04, E-02, FS-03** — Add missing `production-domain-packs.js` entries
9. **FO-02, R-01, FS-01** — Minimum viable vertical data models (pick 1 vertical per sprint)
10. **G-01, G-02, S-02, S-01** — Implement or remove from checkout: AI, roles, push, inventory
11. **H-01 / H-02** — Block healthcare/finance on Scale until compliance story is real

### Phase 2 — Well-Architected Scale tier (quarter+, P2)

12. **X-09 / X-10 / S-06** — Real Zone B isolation OR downgrade marketing claims
13. **S-03** — Custom domain + ACM + Route53 automation
14. **X-11, X-14, X-15** — Observability, legal pages, integration proof in quality gate

### Phase 3 — Enterprise (backlog, P3)

15. **GOV-01, H-04** — Zone C / dedicated account architecture
16. Vertical depth features (GST invoices, commissions, EMR, catalog commerce)

---

## Definition of done — “production-grade SF2”

Use this checklist before claiming SF2 is production-ready for a **plan × vertical**:

- [ ] Step Function **FAILED** when pipeline fails
- [ ] `SF2_QUALITY_GATE_STRICT=true` and all selected features pass smoke tests
- [ ] Cognito users provisioned; seeded credentials work; no local-auth fallback
- [ ] Razorpay live orders + webhook HMAC verified (if payments selected)
- [ ] SES / WhatsApp / Maps smoke-tested when selected (not stub/queued)
- [ ] Public HTML passes `validate_production_html` with no placeholders
- [ ] Vertical has **PACK + seeds + nav** (not `default` fallback)
- [ ] Mobile: real APK or explicit “source only” UX (not broken download)
- [ ] Plan entitlements match enabled API modules (no ghost features)
- [ ] Scale Zone B: real isolation **or** vertical blocked with clear upgrade path

---

## Related docs

- `docs/SF2_PLAN_ARCHITECTURE.md` — plan tier config reference
- `docs/SF2_HYBRID_PLATFORM.md` — pipeline overview
- `.cursor/rules/sf2-production-auth.mdc` — auth + quality gate requirements
