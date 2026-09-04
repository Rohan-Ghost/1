# Zappora.co Production Test Results
**Date:** 2026-09-02 01:27:43 UTC+05:30
**Target:** https://zappora.co
**Device Farm Region:** us-west-2
**Account:** 386441242657

## Test Phases

| Phase | Browser | Platform | Status |
|-------|---------|----------|--------|| API Health | N/A | N/A | **PASS** |
| Desktop | chrome | windows | **PASS** |
| Desktop | firefox | windows | **PASS** |
| Desktop | MicrosoftEdge | windows | **FAIL** |
| Mobile | Android+iOS | Device Farm | **FAIL** |

## Desktop Test Counts (approximate)
- Passed: 98
- Failed: 0
- Skipped: 0

## Mobile Run- Not scheduled or scheduling failed

## Log Files
All detailed logs are in: `C:\Users\paygh\Downloads\zappora-saas-main\zappora-saas-main\tests\devicefarm\results\2026-09-02_011029`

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
