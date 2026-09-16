---
name: SF2 Production Architectures
overview: Five production-grade SF2 architecture options for `sf2-production-deployment`, each consuming SF1 preview artifacts and branching on `platforms[]` selected in onboarding before payment. Includes a shared input contract, Step Functions orchestration pattern, and a side-by-side comparison to choose the right path.
todos:
  - id: manifest-contract
    content: Define app-manifest.v1.json schema and extend SF1 deployer to emit manifestS3Key alongside preview HTML
    status: pending
  - id: payload-lock
    content: Enrich deploy_payload with previewJobId, manifestS3Key, and frozen platforms[] from onboarding before Razorpay capture
    status: pending
  - id: sf2-asl
    content: Author infra/step-functions/sf2-production-deployment.asl.json with Validate → Fetch → Tenant → Parallel platform branches → Domain → Publish
    status: pending
  - id: arch1-capacitor
    content: "Phase 1: Implement Capacitor + Amplify web path (Architecture 1) as default SF2 branches for web/android/ios"
    status: pending
  - id: mobile-build
    content: Create CodeBuild projects for Android APK/AAB and iOS IPA with Secrets Manager signing credentials
    status: pending
  - id: status-stages
    content: Wire real SF2 stage output to zappora-deployments and frontend deployment polling UI
    status: pending
isProject: false
---

# SF2 Production Architecture Options (Web + Android + iOS)

## Current State (baseline)

SF1 already produces unique preview HTML and deploys it to S3/CloudFront via `[infra/step-functions/sf1-preview-pipeline.asl.json](infra/step-functions/sf1-preview-pipeline.asl.json)`. Layer 2 preview runtime is injected at serve-time by `[zappora-backend/services/preview_proxy_service.py](zappora-backend/services/preview_proxy_service.py)`.

Before payment, onboarding captures platform targets in `[frontend/deploy/components/onboarding.js](frontend/deploy/components/onboarding.js)`:

- `platforms: ['web' | 'android' | 'ios' | 'pwa']` (user selects in **Platforms** step, step 6)
- `preview.previewUrl`, `preview.prompt`, `preview.appName`, brand config
- `domain`, `features`, `developerAccounts` (Google Play / Apple when mobile selected)

After payment, this becomes `deploy_payload` in DynamoDB `zappora-payments` and triggers SF2 via `[zappora-backend/services/sf2_trigger_service.py](zappora-backend/services/sf2_trigger_service.py)` → `arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment`.

**Gap today:** SF2 ASL is not source-controlled in repo; `[docs/WORK_LOG.md](docs/WORK_LOG.md)` notes production SF2 may still be a stub. Mobile stages exist in UI/backend stubs (`[zappora-backend/api/projects.py](zappora-backend/api/projects.py)`, `[zappora-backend/workers/deploy_worker.py](zappora-backend/workers/deploy_worker.py)`) but no real build pipelines yet.

---

## Shared SF1 → SF2 Handoff Contract (all 5 architectures)

Introduce an immutable **App Manifest** artifact at end of SF1 (new Lambda step or extend `sf1-zappora-preview-deployer`):

```json
{
  "manifestVersion": "1.0",
  "previewJobId": "1787348768454-5e427e1d",
  "previewUrl": "https://d1m9w6nt5ms7rk.cloudfront.net/previews/....html",
  "htmlS3Key": "previews/1787348768454-5e427e1d.html",
  "manifestS3Key": "previews/1787348768454-5e427e1d.manifest.json",
  "appName": "ttrr",
  "prompt": "...",
  "vertical": "food",
  "brand": { "primaryColor": "#8B0000", "logoText": "T" },
  "sections": ["hero", "services", "booking", "faq", "contact"],
  "hooks": { "actions": ["login", "book", "contact"], "forms": ["contact"] },
  "generatedAt": "ISO-8601"
}
```

**Lock platform selection at payment time** — extend `deploy_payload` (already built by `normalizeDeploymentPayload()` in onboarding) with:


| Field                        | Source            | Purpose                              |
| ---------------------------- | ----------------- | ------------------------------------ |
| `platforms`                  | Onboarding step 6 | SF2 Choice branches                  |
| `preview.manifestS3Key`      | SF1 output        | SF2 fetches canonical artifacts      |
| `preview.previewJobId`       | SF1 `messageId`   | Traceability + idempotency           |
| `features[]`                 | Onboarding        | Enable booking, payments, SMS, etc.  |
| `developerAccounts`          | Onboarding        | Android/iOS signing credentials refs |
| `domain`                     | Onboarding        | Route53/ACM target                   |
| `workspace` / `organization` | Onboarding        | Tenant metadata                      |


**Rule:** SF2 must never re-ask platform choice — it only executes what was frozen in `deploy_payload` at Razorpay capture.

---

## Shared SF2 Orchestration Skeleton (all architectures)

```mermaid
flowchart TB
    Start[PaymentCaptured] --> Validate[ValidateDeployPayload]
    Validate --> Fetch[FetchSF1ManifestAndHtml]
    Fetch --> Tenant[CreateTenantRecord]
    Tenant --> Core[ProvisionCoreBackend]
    Core --> Choice{platforms contains?}

    Choice -->|web| WebBranch[DeployWeb]
    Choice -->|android| AndroidBranch[BuildAndroid]
    Choice -->|ios| IosBranch[BuildIos]

    WebBranch --> Domain[ProvisionDomainAndSSL]
    AndroidBranch --> Domain
    IosBranch --> Domain

    Domain --> Publish[PublishArtifactsToS3]
    Publish --> Notify[SES_SNS_CustomerReady]
    Notify --> EndState[UpdateDynamoDB_ready]
```



**Production controls (MNC-grade, apply to all options):**

- Idempotency key: `razorpay_payment_id` (already used in `[sf2_trigger_service.py](zappora-backend/services/sf2_trigger_service.py)`)
- SQS backpressure + DLQ (already wired via `sf2-trigger` / `sf2_sqs_consumer.py`)
- Per-stage DynamoDB checkpoints in `zappora-deployments`
- Secrets Manager for store signing keys (never in `deploy_payload` plaintext)
- CloudWatch alarms on SF2 failure, CodeBuild failure, ACM validation timeout
- Compensating rollback tasks on partial failure (delete orphan Amplify app, revoke cert)

---

## Architecture 1 — Hybrid PWA + Capacitor Shell (Fastest Production)

**Best for:** SMB rollout, fastest time-to-live, lowest ops cost.

```mermaid
flowchart LR
    SF1[SF1_HTML_and_Manifest] --> Compile[CompileToProductionWeb]
    Compile --> WebHost[AmplifyHosting_CloudFront]
    Compile --> CapShell[CapacitorWrapper]
    CapShell --> CodeBuild[CodeBuild_Android_APK_AAB]
    CapShell --> CodeBuildIOS[CodeBuild_iOS_IPA]
    WebHost --> API[SharedTenantAPI_Lambda_APIGW]
    CodeBuild --> API
    CodeBuildIOS --> API
```




| Platform | Stack                                                                | Output                       |
| -------- | -------------------------------------------------------------------- | ---------------------------- |
| Web      | SF1 HTML → post-process → static site on Amplify + CloudFront        | `https://{slug}.zappora.app` |
| Android  | Capacitor shell loads hosted web app + native plugins (push, camera) | APK + AAB in S3              |
| iOS      | Capacitor + Xcode archive via CodeBuild macOS runner or external EAS | IPA in S3                    |


**SF1 → production transform:** Strip preview-only runtime (`preview-site-bridge.js`, mock APIs); replace with production SDK calling real tenant API. Reuse domain pack semantics from `[frontend/preview/preview-domain-packs.js](frontend/preview/preview-domain-packs.js)` as server-side config.

**Pros:** Reuses SF1 visual uniqueness; one codebase for 3 surfaces; deploy in ~3–8 min.
**Cons:** Mobile is hybrid (not fully native UI); App Store review may flag thin wrappers if not enough native capability.

---

## Architecture 2 — Manifest-Driven Monorepo (Turborepo + Expo)

**Best for:** Long-term maintainability, consistent UX across web and mobile, mid-market scale.

```mermaid
flowchart TB
    SF1[SF1_Manifest] --> Codegen[Codegen_FillMonorepo]
    Codegen --> Repo[apps_web_Nextjs_apps_mobile_Expo_packages_ui]
    Repo --> WebCI[Amplify_Build_Web]
    Repo --> MobileCI[CodeBuild_Expo_EAS]
    WebCI --> CDN[CloudFront]
    MobileCI --> Stores[APK_AAB_IPA_S3]
    CDN --> API[TenantAPI_CDK_Stack]
    Stores --> API
```




| Platform | Stack                                                              | Output                   |
| -------- | ------------------------------------------------------------------ | ------------------------ |
| Web      | Next.js app generated from manifest (theme tokens, copy, sections) | SSR/SSG on Amplify       |
| Android  | Expo (React Native) sharing `packages/ui` + `packages/domain`      | AAB via EAS or CodeBuild |
| iOS      | Same Expo app, separate signing profile                            | IPA                      |


**SF1 role:** Manifest drives codegen — not raw HTML. SF1 preview becomes a **visual proof**; SF2 compiles a typed production repo from the same manifest.

**Pros:** True component reuse; easier testing; enterprise CI/CD patterns (unit tests, lint, SAST).
**Cons:** Preview HTML ≠ production HTML (visual drift risk unless manifest is single source of truth).

---

## Architecture 3 — AI Production Compiler (Bedrock SF2 Codegen)

**Best for:** Maximum fidelity to SF1 unique design; premium tier pricing.

```mermaid
flowchart LR
    SF1[SF1_HTML_CSS_Manifest] --> Bedrock[Bedrock_ProductionCompiler]
    Bedrock --> WebCode[React_Web_App]
    Bedrock --> NativeCode[ReactNative_Mobile_App]
    WebCode --> Amplify[Amplify_Deploy]
    NativeCode --> CodeBuild[Parallel_Mobile_Builds]
    Amplify --> TenantStack[Tenant_Backend_CDK]
    CodeBuild --> TenantStack
```




| Platform | Stack                                                             | Output                 |
| -------- | ----------------------------------------------------------------- | ---------------------- |
| Web      | Bedrock transforms preview HTML → production React + API bindings | Amplify app per tenant |
| Android  | Bedrock generates RN screens from preview structure               | Signed AAB             |
| iOS      | Same RN codebase                                                  | Signed IPA             |


**SF2 steps:** `ExtractDesignTokens` → `GenerateWebRepo` → `GenerateMobileRepo` → `RunTests` → `Deploy`.

**Pros:** Preserves SF1 uniqueness in production; differentiated moat.
**Cons:** Highest cost/latency; needs strong validation gates (lint, security scan, snapshot tests) before deploy.

---

## Architecture 4 — Per-Tenant Siloed Stack (Enterprise / MNC Compliance)

**Best for:** Healthcare, multi-branch chains, data residency, SOC2/ISO buyers.

```mermaid
flowchart TB
    ControlPlane[Zappora_ControlPlane_SF2] --> AssumeRole[STS_AssumeRole_TenantAccount]
    AssumeRole --> Stack[Tenant_Stack_CDK]
    Stack --> Web[Amplify_Web]
    Stack --> API[Lambda_APIGW]
    Stack --> DB[DynamoDB_PerTenant]
    Stack --> CDN[CloudFront_Route53_ACM]
    Stack --> Builds[CodeBuild_Mobile]
    SF1[SF1_Manifest] --> ControlPlane
```




| Platform    | Stack                                                        | Output                  |
| ----------- | ------------------------------------------------------------ | ----------------------- |
| Web         | Dedicated Amplify + CloudFront per workspace                 | Isolated domain         |
| Android/iOS | Builds run in tenant-scoped IAM role; artifacts in tenant S3 | Customer-owned binaries |


**Implementation:** SF2 control plane in account `386441242657`; tenant workloads in child accounts or dedicated OU with SCP guardrails. Cross-account role already hinted in `[scripts/sf2-cross-account-resource-policy.json](scripts/sf2-cross-account-resource-policy.json)`.

**Pros:** Strong isolation, audit trail, enterprise sales story.
**Cons:** Highest AWS cost and operational complexity; slower provisioning (~10–20 min).

---

## Architecture 5 — Shared Core API + Thin Branded Clients (Scale SaaS)

**Best for:** High volume, low marginal cost per tenant, standardized vertical apps.

```mermaid
flowchart TB
    SF1[SF1_Manifest] --> Theme[ThemeAndConfigOnly]
    Theme --> WebStatic[StaticSite_FromPreviewHTML]
    Theme --> MobileConfig[RemoteConfig_JSON_CDN]
    MobileConfig --> RNApp[SharedReactNative_Shell]
    WebStatic --> SharedAPI[MultiTenant_CoreAPI]
    RNApp --> SharedAPI
    SharedAPI --> DDB[SingleTable_TenantPartition]
```




| Platform    | Stack                                                                 | Output                                         |
| ----------- | --------------------------------------------------------------------- | ---------------------------------------------- |
| Web         | SF1 HTML (cleaned) hosted as static site; calls shared API            | Fast deploy (~2 min)                           |
| Android/iOS | One Zappora white-label RN app; per-tenant branding via remote config | Store listing per customer (or enterprise MDM) |


**Pros:** Fastest deploy; lowest infra per tenant; easiest ops at 10k+ tenants.
**Cons:** Less visual uniqueness in mobile; apps may look similar under the hood.

---

## Side-by-Side Comparison


| Criteria                       | A1 Capacitor | A2 Monorepo | A3 AI Compiler | A4 Siloed   | A5 Shared Core |
| ------------------------------ | ------------ | ----------- | -------------- | ----------- | -------------- |
| Time to first production       | **Fast**     | Medium      | Slow           | Slowest     | **Fastest**    |
| Visual fidelity to SF1 preview | High         | Medium      | **Highest**    | High        | Medium         |
| Native mobile quality          | Medium       | **High**    | High           | High        | Low–Medium     |
| Cost per tenant                | Low          | Medium      | High           | **Highest** | **Lowest**     |
| Enterprise compliance          | Medium       | Medium      | Medium         | **Highest** | Low            |
| Engineering complexity         | Low          | Medium      | **High**       | **High**    | Low            |
| Drift risk preview vs prod     | Low          | Medium      | Low            | Low         | Medium         |


---

## Recommended Phased Rollout (pragmatic MNC path)

**Phase 1 (current — Architecture 2):** TypeScript everywhere — **Next.js** web + **React Native (Expo)** mobile via Turborepo monorepo (`sf2/monorepo_codegen.py`). Config: `config/plan-architecture.json` → `clientStack`, env `SF2_ARCHITECTURE_VERSION=2`. Rollback: `SF2_CLIENT_STACK=capacitor-html`.

**Phase 2:** Manifest as single source of truth; CodeBuild `next build` + EAS AAB/IPA from monorepo source (replace pre-rendered static export).

**Phase 3 (enterprise):** Offer Architecture 4 as `enterprise` plan add-on with isolated account provisioning.

Architecture 3 can run as premium "custom design fidelity" tier. Architecture 5 becomes the cost-optimized high-volume backend if tenant count explodes.

---

## SF2 Step Functions — Platform Branch Detail (Phase 1 reference)

```mermaid
flowchart TB
    subgraph sf2 [sf2_production_deployment]
        P1[ParsePlatformsArray]
        P2[ProvisionTenantBackend]
        P3[ParallelPlatforms]

        subgraph webPath [web_branch]
            W1[FetchHtmlFromS3]
            W2[StripPreviewRuntime]
            W3[InjectProductionSDK]
            W4[AmplifyCreateBranch]
            W5[CloudFrontInvalidate]
        end

        subgraph androidPath [android_branch]
            A1[LoadCapacitorTemplate]
            A2[ApplyManifestBranding]
            A3[CodeBuildAPK_AAB]
            A4[UploadToS3Artifacts]
        end

        subgraph iosPath [ios_branch]
            I1[LoadCapacitorTemplate]
            I2[ImportSigningFromSecretsManager]
            I3[CodeBuildArchive]
            I4[UploadIPA]
        end

        P1 --> P2 --> P3
        P3 --> webPath
        P3 --> androidPath
        P3 --> iosPath
    end
```



**Choice logic (ASL):**

```
if "web" in platforms → run webPath
if "android" in platforms → run androidPath (requires developerAccounts.googlePlayConnected or defer to dashboard)
if "ios" in platforms → run iosPath (requires developerAccounts.appleConnected or defer)
if "pwa" in platforms → run webPath + inject service worker manifest
```

Skipped platforms = no-op branch (not an error).

---

## Repo / AWS Deliverables (when implementing chosen architecture)


| Deliverable                | Location / Resource                                                                                                                                           |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SF2 ASL source of truth    | New: `infra/step-functions/sf2-production-deployment.asl.json`                                                                                                |
| SF1 manifest emitter       | Extend `sf1-lambdas/preview-deployer` or new `sf1-manifest-builder` Lambda                                                                                    |
| Manifest schema            | New: `schemas/app-manifest.v1.json`                                                                                                                           |
| SF2 task Lambdas           | New: `sf2-lambdas/` (fetch-artifacts, provision-tenant, build-android, build-ios, publish-domain)                                                             |
| Platform-aware stages      | Update `[zappora-backend/services/step_functions_service.py](zappora-backend/services/step_functions_service.py)` `_default_stages()` to read real SF2 output |
| Payment payload enrichment | Ensure `previewJobId` + `manifestS3Key` stored at SF1 completion in preview context                                                                           |
| CodeBuild projects         | `zappora-mobile-android-build`, `zappora-mobile-ios-build`                                                                                                    |
| Artifact bucket            | `s3://zappora-tenant-artifacts-prod/{workspaceId}/`                                                                                                           |


**Do not touch SF2 production files that affect live SF2 until ASL is reviewed** — add new ASL to repo first, deploy to `386441242657` with versioned state machine alias.

---

## Decision Guide

- Need to ship **this quarter** with minimal risk → **Architecture 1**
- Building for **50+ engineers / long product life** → **Architecture 2**
- **Premium differentiator** is unique AI design in stores → **Architecture 3**
- Selling to **hospitals, banks, franchises** with compliance → **Architecture 4**
- Targeting **10,000 SMB tenants** at low COGS → **Architecture 5**

