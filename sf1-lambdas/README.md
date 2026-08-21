# SF1 Preview Lambdas

Source-controlled Lambdas for the Zappora preview pipeline (`sf1-zappora-preview-pipeline-final`).

## Architecture

| Layer | Owner | Responsibility |
|-------|--------|----------------|
| **Layer 1** | `preview-generator` | Unique HTML/CSS/copy via Bedrock |
| **Layer 2** | `frontend/preview/*` + proxy | Domain packs, app shell, login, booking wizard, dashboard, UPI mock |

The generator **must not** inject inline `window.Zappora` shims. It emits `data-zp-action` / `data-zp-bind` hooks and loads `preview-runtime-loader.js`.

## preview-generator

- `buildPrompt.mjs` — versioned system prompt (v4)
- `postProcess.mjs` — strips conflicting inline runtimes, ensures auth header + loader
- `index.mjs` — Lambda handler

### Deploy

```powershell
.\scripts\deploy-sf1-preview-generator.ps1
```

## State machine

ASL source of truth: `infra/step-functions/sf1-preview-pipeline.asl.json`
