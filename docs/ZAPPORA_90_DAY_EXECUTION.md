# Zappora 90-Day Execution Tracker — L2 → L4 Roadmap

**Last updated:** 2026-09-14 · **Account:** 386441242657 · **Region:** us-east-1  
**Current platform stage:** **L2 early production** → target **L3 scale production** by day 90  
**Owners:** `Product` · `Platform` · `Ops` · `Sales` (assign names in your standup)

---

## Platform scope (Sep 2026)

### Supported verticals (self-serve deploy)

Beauty & Wellness · Fitness · Food & Beverage · Retail · Education · Field Services · Real Estate · Professional Services

### Blocked verticals (platform-wide — deploy rejected)

| Vertical | Reason |
|----------|--------|
| **Healthcare** | Regulated PHI — reopen only via Enterprise + legal review |
| **Finance / Fintech** | RBI / PCI scope |
| **Government** | Sovereign / procurement |
| **Gaming / Gambling** | Store + regulatory |
| **Legal practice** | Professional liability |

Enforcement: `compliance/blocked_verticals.py`, `frontend/config/vertical-policy.js`, SF2 `assert_vertical_supported()`.

---

## Maturity targets

| Stage | Definition | Target date |
|-------|------------|-------------|
| **L2** | Real deploy, auth, payments scaffold, 8 verticals, quality gates | ✅ Today |
| **L3** | Golden customer, Play Internal Test, 30-day SLO green, vertical L3 parity | Day 60 |
| **L4** | Live integrations default, AI eval suite, Enterprise track, optional SOC2 path | Day 90+ |

---

## Phase A — Prove L2 → L3 (Weeks 1–8)

**Goal:** One paying SMB live end-to-end; mobile path proven; SLO measured; Food/Retail fixes on live tenants.

| Week | Workstream | Owner | Deliverable | Pass | Fail |
|------|------------|-------|-------------|------|------|
| **1** | Golden path selection | Product | Pick **Beauty or Fitness** pilot customer (signed LOI or paid) | LOI + plan selected | No committed customer |
| **1** | Live Razorpay | Platform | `RAZORPAY_MODE=live` + live keys on platform Lambdas for pilot tenant | Test charge ₹1 reversed | Still test-only for pilot |
| **1** | Blocked verticals audit | Platform | No Healthcare/Finance/Gov/Gaming/Legal in onboarding dropdown; deploy API returns 403 | `pytest tests/test_sf2_hybrid.py -k healthcare` green | Any blocked vertical deploys |
| **2** | Pilot provisioning | Platform | SF2 deploy pilot app; Cognito users work; owner signs in daily | 7 consecutive owner logins | Auth or nav broken |
| **2** | WhatsApp + email | Ops | `WHATSAPP_*` + `SES_FROM_EMAIL` set; booking confirmation sends | Message received on real phone | Stub/queue only |
| **2** | QA matrix kickoff | Product | Fill `docs/ZAPPORA_QA_MATRIX.csv` for pilot vertical (Web) | ≥80% PASS on admin + customer | <60% PASS |
| **3** | Food/Retail redeploy | Platform | Redeploy **2–3** existing Food/Retail tenants via SF2 | Guest/shopper nav ≠ salon/gym | Old nav still visible |
| **3** | Runtime S3 sync | Platform | `production-*.js` copied to preview/runtime S3 (see OPERATIONS_RUNBOOK) | CloudFront serves new JS hash | Stale runtime |
| **4** | Play Internal Test | Product | One Android APK → Play Console **Internal testing** track | APK installs + login works | Rejected or crash on launch |
| **4** | Pilot payments | Product | Customer booking + Razorpay live payment on pilot tenant | Payment captured in Razorpay dashboard | Mock/test only |
| **5–6** | SLO baseline | Ops | CloudWatch `Zappora-SLO-Production` — zero manual downtime events | 14 days p95 < 800ms on `/health` | p95 > 2s sustained |
| **5–6** | Load re-run | Ops | `scripts/load-test-k6.js` on pilot tenant ID | 0 errors @ 20 VUs / 5 min | Any 5xx > 1% |
| **7–8** | L3 gate review | Product + Ops | **L3 checklist** (below) all PASS | All PASS | Any FAIL → extend Phase A |

### Phase A — L3 exit checklist

- [ ] 1 golden-path customer on **live Razorpay** using app weekly  
- [ ] Play **Internal Test** APK validated  
- [ ] 30-day SLO observation started (publish SLA to pricing **only after** day 30 green)  
- [ ] Food/Retail tenants redeployed with customer nav + order RBAC  
- [ ] Blocked verticals: zero deploys in compliance audit log  

**Scripts**

```powershell
$env:AWS_PROFILE = "zappora"
.\scripts\setup-production-integrations.ps1
.\scripts\golden-path-matrix.ps1
.\scripts\redeploy-vertical-tenants.ps1 -Vertical food -Count 2
.\scripts\redeploy-vertical-tenants.ps1 -Vertical retail -Count 1
python -m pytest tests/test_sf2_hybrid.py tests/test_blocked_verticals.py -q
```

---

## Phase B — Vertical L3 parity (Weeks 9–16)

**Goal:** Every **supported** vertical has dedicated customer/staff nav (not borrowed gym/salon packs).

| Week | Workstream | Owner | Deliverable | Pass | Fail |
|------|------------|-------|-------------|------|------|
| **9** | Food + Retail | Platform | Menu → cart/checkout → order history (customer) | QA matrix Food/Retail customer rows PASS | Gym/salon labels in customer nav |
| **9** | Education | Platform | Student/Instructor nav + enrollments view | `student@` login sees Courses/Enrollments | Workouts/Membership visible |
| **10** | Field Services | Platform | Technician dispatch nav + customer job tracking | Maps + jobs visible per role | Generic trainer nav |
| **10** | Real Estate | Platform | Buyer/Agent nav — listings, visits, CRM leads | Buyer sees Listings/Visits only | Gym KPIs on buyer dashboard |
| **11** | Mobile positioning | Product | Publish **web-first + hybrid mobile** positioning doc | Marketing + pricing aligned | Claims "native iOS/Android" |
| **11** | EAS scaffold (optional) | Platform | `eas.json` + CI job for one pilot APK rebuild | Reproducible APK build | Manual-only APK |
| **12** | Vertical QA sweep | Product | Complete QA matrix for all 8 verticals × Web | ≥75% PASS per vertical | Any vertical <50% |
| **13–14** | Android regression | Platform | Capacitor shell smoke on 3 verticals | Login + nav + booking on device | WebView crash |
| **15–16** | Phase B gate | Product | All 8 verticals dedicated nav in `production-domain-packs.js` | Code review + QA sign-off | Any vertical uses `CUSTOMER_NAV` alias |

### Phase B — nav ownership map

| Vertical | Customer nav highlights | Staff nav highlights |
|----------|-------------------------|----------------------|
| Beauty | Appointments, Packages | My Clients, Services |
| Fitness | Sessions, Membership, Workouts | Members, Classes |
| Food | Menu, Reservations, Orders | POS, Kitchen |
| Retail | Shop, Cart, Orders | Catalog, Inventory |
| Education | Courses, Enrollments | Students, Schedule |
| Field | Jobs, Track tech | Dispatch, Map |
| Real Estate | Listings, Site visits | Leads, Buyers |
| Pro Services | Bookings, Profile | Schedule, Clients |

---

## Phase C — Platform L3 → L4 (Weeks 17–26+, quarter 2)

**Goal:** Production defaults for integrations, AI quality measurement, Enterprise path documented — **no false enterprise claims**.

| Week | Workstream | Owner | Deliverable | Pass | Fail |
|------|------------|-------|-------------|------|------|
| **17–18** | Live integrations default | Platform | Growth/Scale deploys fail quality gate if SES/WhatsApp unset (strict) | Gate blocks stub paths | Silent stub success |
| **18** | Razorpay live default | Platform | Document + enforce live mode for new Growth/Scale tenants | Live keys in tenant manifest | Test keys on new Scale |
| **19–20** | AI quality layer | Platform | `scripts/ai-deploy-quality-eval.py` — prompt → deploy success rate | Weekly report ≥95% on golden prompts | <90% without root-cause |
| **20** | Regression automation | Platform | CI runs QA matrix subset (Fitness + Beauty smoke) | Green on main | Red >24h |
| **21–22** | Enterprise track | Sales + Platform | Dedicated VPC/cell **sales-led** only (`SCALE_TIER_HONEST_POSITIONING.md`) | No self-serve Enterprise infra claims | Marketing overclaim |
| **23–24** | Compliance path | Legal + Ops | Lawyer review checklist complete; AWS BAA in Artifact | Templates signed off | Unsigned templates in prod |
| **25–26** | Healthcare reopen eval | Product + Legal | Decision doc: reopen Healthcare on Enterprise only? | Board/legal sign-off | Self-serve healthcare enabled |
| **26+** | SOC2 (optional) | Ops | SOC2 readiness gap assessment if Enterprise pipeline | Scoped roadmap | Promising certification date |

### Phase C — AI eval metrics (target)

| Metric | Target | Source |
|--------|--------|--------|
| Prompt → preview success | ≥98% | SF1 pipeline logs |
| Preview → deploy success | ≥95% | Step Functions `sf2-production-deployment` |
| Deploy → quality gate pass | ≥90% strict | `SF2_QUALITY_GATE_STRICT=true` |
| Post-deploy smoke (auth + booking) | 100% golden set | `scripts/golden-path-matrix.ps1` |

---

## Week-by-week calendar (Days 1–90)

| Day | Week | Phase | Focus |
|-----|------|-------|-------|
| 1–7 | 1 | A | Pilot customer + live Razorpay + blocked vertical audit |
| 8–14 | 2 | A | Pilot deploy + WhatsApp/SES + QA matrix start |
| 15–21 | 3 | A | Food/Retail redeploy + runtime S3 sync |
| 22–28 | 4 | A | Play Internal Test + pilot live payment |
| 29–42 | 5–6 | A | SLO baseline + load test |
| 43–56 | 7–8 | A | L3 gate review |
| 57–63 | 9 | B | Food/Retail/Education nav QA |
| 64–70 | 10 | B | Field + Real Estate nav QA |
| 71–77 | 11 | B | Mobile positioning + EAS scaffold |
| 78–84 | 12 | B | Full vertical QA sweep |
| 85–90 | 13–14 | B | Mobile regression + Phase B gate |

Days 91+ continue Phase C per table above.

---

## Automated execution (production)

Run the full Phase A→C gate sequence:

```powershell
$env:AWS_PROFILE = "zappora"
.\scripts\run-phase-execution.ps1 -Phase All
# Optional live tenant smoke:
.\scripts\run-phase-execution.ps1 -Phase A -LiveTenantId tenant_test100926
```

| Script | Phase | Purpose |
|--------|-------|---------|
| `scripts/run-phase-execution.ps1` | A/B/C | Master orchestrator |
| `scripts/golden-path-matrix.ps1` | A | Pytest + AI eval + optional live smoke |
| `scripts/run-l3-exit-gate.ps1` | A | L3 automated gate before Phase B |
| `scripts/sync-production-runtime-s3.ps1` | A | Push runtime JS to tenant S3 |
| `scripts/setup-slo-30day-watch.ps1` | A | SLO dashboard + CloudWatch alarms |
| `scripts/redeploy-vertical-tenants.ps1` | A | SF2 redeploy Food/Retail tenants |
| `scripts/ai-deploy-quality-eval.py` | C | Prompt → deploy success rate |
| `config/golden-path-pilot.json` | A | Beauty/Fitness pilot checklist |
| `docs/MOBILE_POSITIONING.md` | B | Web-first + hybrid mobile positioning |

---

## Historical deliverables (completed)

| Item | Location | Status |
|------|----------|--------|
| Golden-path matrix runner | `scripts/golden-path-matrix.ps1` | ✅ |
| Integration setup | `scripts/setup-production-integrations.ps1` | ✅ |
| Vertical quality gates | `sf2/vertical_quality_gate.py` | ✅ |
| Production shell + domain packs | `frontend/runtime/` | ✅ |
| Food/Retail/Edu/Field/RE customer nav | `production-domain-packs.js` | ✅ Sep 14 |
| Blocked verticals enforcement | `compliance/blocked_verticals.py` | ✅ Sep 14 |
| QA matrix spreadsheet | `docs/ZAPPORA_QA_MATRIX.csv` | ✅ |
| Load tests + SLO dashboard | `scripts/load-test-k6.js`, CloudWatch | ✅ |
| Capability + MNC docs | `docs/ZAPPORA_*.md` | ✅ |

---

## Load test baseline (2026-09-13)

Tenant `tenant_test100926` — 20 requests per gateway:

| Gateway | OK | Fail | Avg ms | p95 ms |
|---------|-----|------|--------|--------|
| Launch | 20 | 0 | 414 | 2512 |
| Growth | 20 | 0 | 325 | 824 |
| Scale | 20 | 0 | 313 | 817 |

**Do not publish SLA until 30-day observation on `Zappora-SLO-Production` is green.**

---

## Manual steps (your credentials)

1. **Razorpay live** — `RAZORPAY_MODE=live` + `rzp_live_*` keys  
2. **WhatsApp** — `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`  
3. **Play Console** — Internal Test track (`docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md`)  
4. **Legal** — `docs/LEGAL_TEMPLATE_REVIEW_CHECKLIST.md`  
5. **Healthcare** — **blocked**; do not enable until Enterprise legal sign-off  

---

## Related docs

| Doc | Purpose |
|-----|---------|
| `ZAPPORA_CAPABILITY_SHEET.md` | Sales positioning |
| `ZAPPORA_MNC_READINESS.md` | Honest MNC gap assessment |
| `ZAPPORA_QA_MATRIX.csv` | Role × screen × platform QA |
| `ZAPPORA_SLA_FRAMEWORK.md` | SLA publishing rules |
| `SCALE_TIER_HONEST_POSITIONING.md` | No fake dedicated VPC claims |
| `OPERATIONS_RUNBOOK.md` | Incident + deploy procedures |
