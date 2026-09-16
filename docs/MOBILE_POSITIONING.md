# Zappora Mobile — Honest Positioning (Phase B)

**Last updated:** 2026-09-14 · **Audience:** Sales, Product, Customers

## What Zappora ships today

| Platform | Technology | Store-ready? |
|----------|------------|--------------|
| **Web** | Next.js (TypeScript) static export on Amplify — Architecture 2 | ✅ Primary surface |
| **Android** | React Native (Expo) from Turborepo monorepo; Capacitor fallback via env | ✅ Expo source + EAS AAB path |
| **iOS** | React Native (Expo) — shared `packages/ui` + `packages/domain` | ⚠️ Source + EAS build path; not auto-submitted |

## Approved language

**Use:**
- "Web-first business app with mobile companion apps for Android and iOS"
- "Android installable APK for Internal Testing or direct distribution"
- "iOS Expo project ready for your Apple Developer account and EAS build"
- "Same tenant API, auth, and payments across web and mobile"

**Do not use:**
- "Fully native iOS/Android apps" (unless Enterprise custom native sprint)
- "Guaranteed App Store approval"
- "Native performance parity with Instagram/Uber"

## Architecture

```
Prompt → SF2 Deploy
  ├── Web app (CloudFront /live/{project_id}/)
  ├── Android APK (Capacitor WebView → same web shell + production runtime)
  └── iOS Expo zip (App.tsx + app.json + eas.json scaffold)
```

Mobile apps call the **same tenant API** (`umb7hbo965` / plan gateways) with Cognito Bearer tokens — not a separate mobile backend.

## Play Store path (Phase A deliverable)

1. Deploy tenant with Android platform selected  
2. Download APK from deploy artifacts  
3. Google Play Console → **Internal testing** track  
4. Privacy/Terms/Refund URLs from `live/{project_id}/legal/`  
5. Data Safety form from store readiness manifest  

See `docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md`.

## EAS build path (Phase B scaffold)

Each Expo zip includes `eas.json`. Customer or Zappora ops runs:

```bash
npm install -g eas-cli
eas login
eas build --platform android --profile production
eas build --platform ios --profile production
```

## When to invest in deeper native UX

| Trigger | Action |
|---------|--------|
| 10+ paying mobile-heavy tenants | Dedicated mobile squad |
| Store rejection for WebView policy | Enhance native shell (splash, offline, push native) |
| Enterprise deal > ₹50L ARR | Custom native modules quote |

## Related

- `docs/ZAPPORA_90_DAY_EXECUTION.md` — Phase B weeks 11–14  
- `docs/GOOGLE_PLAY_SUBMISSION_PLAYBOOK.md`  
- `provisioning/mobile_builder.py` — artifact generator  
