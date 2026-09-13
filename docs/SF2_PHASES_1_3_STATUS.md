# SF2 Phases 1–3 — Implementation Status (2026-09-13)

This documents what was implemented in the production-grade push. **Full MNC parity for every vertical remains a multi-quarter program**; this release closes the highest-impact platform gaps.

## Phase 1 — Implemented

| ID | Item | Status |
|----|------|--------|
| X-06 | Razorpay mock blocked in strict production verify | ✅ |
| FO-01/02 | Food vertical pack + seeds | ✅ |
| R-04 | Retail pack + expanded seeds | ✅ (catalog API depth: partial) |
| E-02 | Education pack + seeds | ✅ |
| FS-03 | Field Services pack + seeds | ✅ |
| BS-01 | Business Services pack + seeds | ✅ |
| G-01 | AI assistant API (`POST /ai`, Bedrock + fallback) | ✅ |
| G-02 | Role management API (`GET /roles`, `PATCH /roles/{id}`) | ✅ |
| S-01 | Inventory API + quality gate smoke | ✅ (dashboard UX: uses existing admin) |
| S-02 | Push via SNS (`push_service.py`) | ✅ (requires `SNS_PUSH_TOPIC_ARN`) |
| X-13 | Strict mobile gate (expo/APK required for android) | ✅ |

## Phase 2 — Implemented

| ID | Item | Status |
|----|------|--------|
| X-14 | Legal pages uploaded to `live/{project_id}/legal/` | ✅ |
| X-14 | Store identity URLs point to CloudFront legal paths | ✅ |
| X-15 | WhatsApp strict gate with optional live send | ✅ (`WHATSAPP_QUALITY_GATE_PHONE`) |
| X-11 | Observability metadata applied per plan tier | ✅ (log group naming) |
| S-03 | Custom domain automation | ✅ Route53 CNAME for `*.zappora.co` via `domain_provisioner.py` |
| X-09/10 | Real Scale VPC isolation | ⏳ Requires infra sprint (Zone B/C gated) |
| X-12 | Lambda 900s timeout | ✅ sf2-hybrid-pipeline |
| X-16 | Compliance audit CloudWatch trail | ✅ `SF2_COMPLIANCE_AUDIT=true` |

## Supported verticals (production)

Beauty, Fitness, Food, Retail, Education, Field Services, Healthcare (Scale), Real Estate, Professional Services.

**Removed (not supported):** Finance, Government, Gaming, Legal practice — blocked at preview and deploy with clear error.

## Phase 3 — Compliance governance

| ID | Item | Status |
|----|------|--------|
| Governance | Per-vertical controls via `vertical_governance.py` | ✅ |
| Healthcare | HIPAA-ready controls + consent API + Scale plan gate | ✅ |
| Finance/Gov/Gaming | Removed — `VerticalNotSupportedError` | ✅ |
| Legal | Industry T&C + Privacy + Refund on web, Android, iOS | ✅ |

## Env vars for production

| Variable | Purpose |
|----------|---------|
| `SF2_QUALITY_GATE_STRICT=true` | Block deploy on quality failures |
| `ZAPPORA_PRODUCTION_AUTH=true` | Cognito-only auth |
| `SNS_PUSH_TOPIC_ARN` | Scale push notifications |
| `WHATSAPP_QUALITY_GATE_PHONE` | Strict WhatsApp send proof |
| `SF2_ZONE_B_IMPLEMENTED=true` | Enable healthcare/finance/gaming |
| `SF2_ZONE_C_IMPLEMENTED=true` | Enable government |

## Remaining XL work (honest backlog)

- Full native mobile UX per vertical (beyond Expo shell)
- Automated Play Console / App Store Connect submission
- Real Scale VPC isolation (Enterprise custom) — see `docs/SCALE_TIER_HONEST_POSITIONING.md`
- Healthcare EMR + HIPAA BAA workflow
- Load-tested SLA numbers published to sales
