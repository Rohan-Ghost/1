# SF2 Production Roadmap — Execution Tracker

**Goal:** MNC-grade, end-to-end production SF2 for all plans × verticals.  
**Reality:** Phases 1–3 are **multi-quarter** engineering (estimated 6–12+ months with a small team).  
**Phase 0** is the minimum bar before claiming any plan is “production-grade.”

---

## Phase 0 — Stop false positives (P0) ✅ In progress

| ID | Item | Status | Notes |
|----|------|--------|-------|
| X-01 | SF2 ASL `Fail` on pipeline failure | ✅ Done | `infra/step-functions/sf2-production-deployment.asl.json` |
| X-02 | `SF2_QUALITY_GATE_STRICT=true` | ✅ Done | CDK + deploy scripts |
| X-03 | Deploy `zappora-deploy-api` with unified zip | ✅ Done | `deploy-lambda-umb7hbo965.ps1` |
| X-04 | Cognito Admin IAM | ✅ Done | `scripts/setup-cognito-provision-iam.ps1` |
| X-05 | No local-auth fallback in production | ✅ Done | `ZAPPORA_PRODUCTION_AUTH` + `api.py` |
| B-01 | Beauty salon dashboard nav | ✅ Done | `production-domain-packs.js` |

**Deploy:** Run `setup-cognito-provision-iam.ps1`, `deploy-lambda-umb7hbo965.ps1`, update Step Function ASL, upload runtime JS to S3.

---

## Phase 1 — Honor plan + vertical promises (4–8 weeks)

| Sprint | Items | Effort |
|--------|-------|--------|
| 1.1 | X-06 Razorpay live enforcement; block mock at go-live | M |
| 1.2 | FO-01 + FO-02 Food vertical pack + menu/reservation seeds | L |
| 1.3 | R-01 + R-04 Retail catalog entity model + pack | XL |
| 1.4 | E-02 Education pack + batch/fee seeds (MVP) | L |
| 1.5 | FS-03 Field Services pack + dispatch MVP | L |
| 1.6 | G-01 AI assistant API OR remove from checkout | L |
| 1.7 | G-02 Role management UI + dynamic RBAC OR remove | L |
| 1.8 | S-02 Push via SNS/Pinpoint OR remove Scale claim | L |
| 1.9 | S-01 Inventory dashboard UX wired to API | L |
| 1.10 | X-13 Mobile APK gate — fail strict if no installable APK when android selected | M |

**Exit criteria:** Launch/Growth features in checkout either work or are hidden. Food + Retail + Education + Field have non-default packs.

---

## Phase 2 — Well-Architected Scale (quarter)

| Sprint | Items | Effort |
|--------|-------|--------|
| 2.1 | X-09/X-10/S-06 Real Zone B VPC module OR downgrade Scale marketing | XL |
| 2.2 | S-03 Custom domain Route53 + ACM automation | L |
| 2.3 | X-11 CloudWatch log retention per plan tier | M |
| 2.4 | X-14 Legal pages provisioned to S3, not fake URLs | M |
| 2.5 | X-15 WhatsApp live send in quality gate | S |
| 2.6 | X-12 Lambda timeout alignment (900s + memory) | S |
| 2.7 | Per-plan API GW throttle automation | M |

**Exit criteria:** Scale tier matches either real isolation or honest “shared Scale” branding.

---

## Phase 3 — Enterprise & vertical depth (backlog)

| Area | Items | Effort |
|------|-------|--------|
| Healthcare | H-01 EMR-adjacent model, H-02 HIPAA controls | XL |
| Finance | FI-01 PCI tokenization, ledger | XL |
| Government | GOV-01 Zone C dedicated account | XL |
| Fitness/Beauty depth | GST invoices, commissions, inventory | L each |
| Commerce | Cart, checkout, returns (Retail) | XL |

---

## How to run the next sprint

1. Pick one vertical from Phase 1 (recommend **Food** after Beauty nav).
2. Add `PACKS['Food & Beverage']` + `VERTICAL_SEEDS['food']` + dashboard views.
3. Extend `feature_quality_gate.py` smoke tests for that vertical.
4. Re-run SF2 with `SF2_QUALITY_GATE_STRICT=true` and confirm Step Function **FAILED** on intentional break.

See `docs/SF2_PRODUCTION_GAP_CHECKLIST.md` for full gap IDs.
