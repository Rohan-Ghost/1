# Zappora MNC Production Readiness — Honest Assessment

**Last updated:** 2026-09-14 · **Account:** 386441242657

## What "MNC production grade" means for Zappora

Zappora ships **production-ready artifacts and controls** for **8 supported SMB verticals**. It does **not** guarantee third-party outcomes (store approval, certifications) that only Google, Apple, or accredited auditors can grant.

| Claim | Status | Evidence |
|-------|--------|----------|
| Prompt → deploy with quality gates | ✅ Production | `SF2_QUALITY_GATE_STRICT`, hybrid tests |
| 8 vertical APIs + role-based dashboards | ✅ Production | `vertical_modules.py`, `production-domain-packs.js` |
| Store-ready artifacts | ✅ Production | Legal pages, bundle IDs, Data Safety manifest, account deletion |
| Blocked regulated verticals | ✅ Enforced | `blocked_verticals.py`, deploy API rejection |
| **Guaranteed Play/App Store approval** | ❌ Impossible to guarantee | Google/Apple decide; readiness gate + playbooks |
| **Healthcare / HIPAA apps** | ❌ **Blocked self-serve** | Code retained for future Enterprise; deploy rejected |
| **Load-tested SLA** | ⚠️ Infrastructure ready | k6 + SLO dashboard; publish SLA only after 30-day pass |

## Supported vs blocked

**Supported:** Beauty, Fitness, Food, Retail, Education, Field Services, Real Estate, Professional Services.

**Blocked platform-wide:** Healthcare, Finance, Government, Gaming, Legal practice.

## Shipped platform capabilities

### Vertical L3 nav (Sep 2026)
- Food/Retail: dedicated guest/shopper nav (not salon/gym)
- Education/Field/Real Estate: dedicated student/technician/buyer nav
- Mobile bottom nav for customer roles (≤768px)

### App stores
- Data Safety + App Privacy manifest generators
- Store readiness gate: `storeApprovalGuaranteed: false`
- Hardened account deletion

### SLA & performance
- k6: `scripts/load-test-k6.js`
- SLO dashboard: `Zappora-SLO-Production` in CloudWatch
- Design target: 99.9% availability, p95 < 800ms

### 90-day roadmap
- Week-by-week L2→L4 plan: `docs/ZAPPORA_90_DAY_EXECUTION.md`
- QA matrix: `docs/ZAPPORA_QA_MATRIX.csv`

## Manual steps still required

1. Golden-path paying customer (Beauty or Fitness pilot)
2. Google Play Internal Test (your Console)
3. Razorpay live + WhatsApp keys for Growth/Scale
4. Legal counsel sign-off on templates
5. Publish SLA only after 30-day SLO observation
6. Healthcare reopen only after Enterprise legal review (not before)
