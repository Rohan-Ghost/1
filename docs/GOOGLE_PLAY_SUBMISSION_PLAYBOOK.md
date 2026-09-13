# Google Play Internal Testing — Submission Playbook

Zappora generates artifacts; **you** complete Play Console steps.

## Prerequisites from Zappora deploy

- [ ] Unique Android package: `app.zappora.{slug}.{shortId}`  
- [ ] Privacy URL: `https://d1m9w6nt5ms7rk.cloudfront.net/live/{project_id}/legal/privacy.html`  
- [ ] Terms URL: `.../legal/terms.html`  
- [ ] Refund URL: `.../legal/refund.html`  
- [ ] Expo source or APK from deploy success screen  
- [ ] Demo login credentials (admin + customer from domain pack)  

## Build APK (if source only)

1. Download Expo source zip from deploy artifacts  
2. `npm install` / `npx expo prebuild`  
3. `eas build --platform android --profile production`  
   Or use Zappora CodeBuild project `zappora-mobile-apk-build` when APK URL is present  

## Play Console — Internal testing track

1. [Google Play Console](https://play.google.com/console) → Create app  
2. **App content**
   - Privacy policy URL (from deploy)  
   - Ads: No (unless you add ads)  
   - Content rating: complete questionnaire  
   - Target audience: set accurately  
   - Data safety: declare collection (name, email, phone, payment refs)  
   - Account deletion: link to in-app delete or web form — Zappora provides `POST /account/delete`  
3. **Release → Testing → Internal testing**
   - Upload AAB/APK  
   - Release notes  
   - Add tester emails  
4. Submit for review (internal tests review faster than production)  

## Common rejections & fixes

| Issue | Fix |
|-------|-----|
| Missing privacy policy | Verify legal URLs load over HTTPS |
| Duplicate / template app | Unique package + 2+ native features (booking + payments) |
| Broken login | Provide demo credentials in App access section |
| Data safety mismatch | Align form with privacy policy text |

## iOS (App Store Connect)

Same legal URLs. Build IPA via EAS. Complete App Privacy labels. Sign in with Apple if adding social login later.

## Internal test checklist

- [ ] Install on physical Android device  
- [ ] Sign in with demo account  
- [ ] Complete one booking or vertical flow (order/cart/enrollment)  
- [ ] Open Terms & Conditions from app  
- [ ] Test account deletion from Profile  

Record execution ID and app version for support.
