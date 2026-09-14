# Zappora Capability Sheet (Sales & Product)

**Last updated:** 2026-09-14 · **Production account:** 386441242657

## What Zappora is

AI app generator: **prompt → preview → pay → production deploy** for web + Android + iOS with live tenant API, Cognito auth, Razorpay payments, and domain-specific dashboards.

## Supported business types

| Vertical | Min plan | Production status |
|----------|----------|-------------------|
| Beauty & Wellness | Launch | ✅ Booking + payments + salon dashboard |
| Fitness | Launch | ✅ Strongest vertical — gym/studio |
| Food & Beverage | Launch | ✅ Orders, KOT/kitchen API + customer nav |
| Retail | Launch | ✅ Cart, checkout, inventory + shopper nav |
| Education | Launch | ✅ Enrollments API + student/instructor nav |
| Field Services | Launch | ✅ Jobs + dispatch + technician nav |
| Professional Services | Launch | ✅ CRM + booking |
| Real Estate | Launch | ✅ CRM leads + buyer/agent nav |

**Blocked (not offered):** Healthcare, Finance, Fintech, Government, Gaming, Legal practice. Deploy API rejects these categories platform-wide.

## Plans

| | Launch | Growth | Scale |
|---|--------|--------|-------|
| Platforms | Web, iOS, Android | Same | Same |
| Auth + booking | ✅ | ✅ | ✅ |
| Payments (Razorpay) | ✅ | ✅ | ✅ |
| WhatsApp, email, maps | ✅ | ✅ | ✅ |
| AI assistant | — | ✅ | ✅ |
| Role management | — | ✅ | ✅ |
| Inventory | — | add-on | ✅ |
| Push (SNS) | — | add-on | ✅ |
| API keys + white-label | — | — | ✅ |

## What every deploy includes

- Live web app on CloudFront CDN  
- Privacy, Terms & Conditions, Refund policy (vertical-specific)  
- Unique iOS bundle ID + Android package per app  
- Mobile Expo source + legal URLs for store submission  
- Quality gate (`SF2_QUALITY_GATE_STRICT`) — failed deploys block go-live  
- Cognito-provisioned admin/staff/customer logins  

## Integrations (env-dependent)

| Integration | Required for |
|-------------|--------------|
| Razorpay | Payments feature |
| SES | Email feature |
| WhatsApp Cloud API | WhatsApp feature |
| Amazon Location | Maps feature |
| SNS | Scale push notifications |

## Scale tier — honest positioning

Scale provides **higher API limits, premium UI tier, inventory/push/white-label**. Infrastructure is **shared AWS platform** (not dedicated VPC per tenant) unless Enterprise custom deal. See `docs/SCALE_TIER_HONEST_POSITIONING.md`.

## Capacity (design targets, load-test before SLA)

| Plan | API throttle (shared gateway) | Design cell capacity |
|------|------------------------------|----------------------|
| Launch | 1,000 req/s | 100K users/cell |
| Growth | 5,000 req/s | 1M users/cell |
| Scale | 20,000 req/s | 10M users/cell |

## App store

Zappora generates store-ready **legal URLs, unique bundle IDs, and in-app Terms links**. **Human review and Play Console / App Store Connect steps are required** — see `docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md`.

## What we don't claim

- Guaranteed Play Store / App Store approval  
- Full EMR or HIPAA BAA out of the box  
- Dedicated VPC per tenant on Scale (without Enterprise)  
- Finance, government, gaming, legal practice, or **healthcare** apps (blocked until Enterprise legal review)
