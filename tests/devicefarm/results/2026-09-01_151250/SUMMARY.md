# Zappora.co Production Test Results
**Date:** 2026-09-01 15:30:17 UTC+05:30
**Target:** https://zappora.co
**Device Farm Region:** us-west-2
**Account:** 386441242657

## Test Phases

| Phase | Browser | Platform | Status |
|-------|---------|----------|--------|| API Health | N/A | N/A | **FAIL** |
| Desktop | chrome | windows | **FAIL** |
| Desktop | firefox | windows | **FAIL** |
| Desktop | chrome | mac os x | **FAIL** |
| Mobile | Android+iOS | Device Farm | **FAIL** |

## Desktop Test Counts (approximate)
- Passed: 92
- Failed: 4
- Skipped: 0

## Mobile Run- Not scheduled or scheduling failed

## Log Files
All detailed logs are in: `C:\Users\paygh\Downloads\zappora-saas-main\zappora-saas-main\tests\devicefarm\results\2026-09-01_151250`

## Test Coverage
- Homepage (hero, sections, modals, footer)
- Navigation (header, footer, pricing link)
- Pricing page (schema, Razorpay, AWS config)
- SEO & Security (HTTPS, meta, headers, mixed content)
- API Health (all pages, API gateways, CORS, config JS)
- Auth Guards (dashboard redirect, generate auth, Cognito)
- Preview & Early Access pages
- Forms & UI (inputs, color picker, accessibility)
- Mobile web (homepage, pricing, preview, auth)
