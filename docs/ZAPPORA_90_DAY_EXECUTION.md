# Zappora 90-Day Execution Tracker

**Goal:** Production-grade prompt → deploy for all supported verticals.  
**Account:** 386441242657 · **Region:** us-east-1

## Status summary

| Phase | Weeks | Status |
|-------|-------|--------|
| Stabilize | 1–2 | ✅ Scripts + integrations scaffold |
| Vertical L2 batch 1 | 3–6 | ✅ Food/Retail/Education/Field UI + API |
| Vertical L2 batch 2 | 7–10 | ✅ Healthcare/Real Estate/Pro + vertical gates |
| Scale & ops | 11–12 | ✅ Load test scripts, alarms, runbooks, capability sheet |

## Supported verticals

Beauty, Fitness, Food, Retail, Education, Field Services, Healthcare (Scale), Real Estate, Professional Services.

**Not supported:** Finance, Government, Gaming, Legal practice.

## Deliverables shipped

| Item | Location |
|------|----------|
| Golden-path matrix runner | `scripts/golden-path-matrix.ps1` |
| Integration setup | `scripts/setup-production-integrations.ps1` |
| Vertical quality gates | `sf2/vertical_quality_gate.py` |
| Vertical dashboard UI | `frontend/runtime/production-app-shell.js` |
| Vertical API runtime | `frontend/runtime/production-runtime.js` |
| Account deletion (Play Store) | `POST /account/delete` |
| Load tests | `scripts/load-test-tenant-apis.ps1` |
| CloudWatch alarms | `scripts/setup-cloudwatch-alarms.ps1` |
| Operations runbook | `docs/OPERATIONS_RUNBOOK.md` |
| Capability sheet (sales) | `docs/ZAPPORA_CAPABILITY_SHEET.md` |
| Google Play playbook | `docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md` |
| Legal review checklist | `docs/LEGAL_TEMPLATE_REVIEW_CHECKLIST.md` |
| Scale honest positioning | `docs/SCALE_TIER_HONEST_POSITIONING.md` |

## Manual steps (require your credentials)

1. **Razorpay live** — set `RAZORPAY_MODE=live` + live keys when ready  
2. **WhatsApp** — set `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`  
3. **Lawyer review** — use `docs/LEGAL_TEMPLATE_REVIEW_CHECKLIST.md`  
4. **Google Play Internal Test** — follow `docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md` with your Play Console account  

## Load test results (2026-09-13)

Tenant `tenant_test100926` — 20 requests per gateway:

| Gateway | OK | Fail | Avg ms | p95 ms |
|---------|-----|------|--------|--------|
| Launch | 20 | 0 | 414 | 2512 |
| Growth | 20 | 0 | 325 | 824 |
| Scale | 20 | 0 | 313 | 817 |

SLO dashboard: `Zappora-SLO-Production` in CloudWatch. Publish SLA to sales only after 30-day observation.


```powershell
$env:AWS_PROFILE = "zappora"
.\scripts\setup-production-integrations.ps1
.\scripts\golden-path-matrix.ps1
python -m pytest tests/test_sf2_hybrid.py -q
```
