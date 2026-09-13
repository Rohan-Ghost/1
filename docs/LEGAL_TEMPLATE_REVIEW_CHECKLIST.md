# Legal Template Review Checklist (Lawyer Pass)

Templates: `compliance/legal_templates.py` → published to `live/{project_id}/legal/`

**This is not legal advice.** Engage qualified counsel for India + your target markets.

## Documents per deploy

- [ ] Privacy Policy (`privacy.html`)
- [ ] Terms & Conditions (`terms.html`)
- [ ] Refund & Cancellation Policy (`refund.html`)

## Cross-cutting review

- [ ] Business legal name and contact details populate correctly  
- [ ] Data collection purposes match actual app features (booking, payments, push)  
- [ ] Third-party processors listed (AWS, Razorpay, Meta/WhatsApp if enabled)  
- [ ] Data subject rights (access, correction, deletion) with contact path  
- [ ] Governing law: India — appropriate for target customers  
- [ ] Account deletion flow documented (`POST /account/delete`) for Play Store compliance  

## Vertical addenda

| Vertical | Review focus |
|----------|--------------|
| Beauty | Patch tests, allergy records |
| Fitness | Health disclaimer, injury liability |
| Food | Allergen disclosure, FSSAI references if applicable |
| Retail | Returns, warranty, shipping |
| Education | Student records, fee refund |
| Field | Job site access, safety |
| Healthcare | PHI handling, consent, emergency disclaimer — **not full HIPAA BAA** |
| Real Estate | RERA/brokerage disclaimers if applicable |
| Professional Services | Scope of advice vs formal engagement |

## Sign-off

| Role | Name | Date | Approved |
|------|------|------|----------|
| Legal counsel | | | |
| Product owner | | | |

After approval, set `LEGAL_TEMPLATES_REVIEWED=true` in internal ops tracker (optional env flag for audit).
